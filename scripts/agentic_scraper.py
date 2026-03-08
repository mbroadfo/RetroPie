"""
Agentic Scraper - Python does mechanics, LLM interprets
Architecture: Python worker script handles ALL mechanical work:
- URL construction
- Page fetching (Playwright)
- Controls section extraction (regex)
- CSV updates
- Screenshot cleanup

LLM only interprets the extracted Controls text (200 tokens vs 15,000)
"""

import asyncio
import base64
import csv
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path
from playwright.async_api import async_playwright
from datetime import datetime
from typing import Optional, Dict, List


class ArcadeControlExtractor:
    """Extracts arcade control data from multiple sources with fallback"""
    
    def __init__(self, csv_path: str):
        self.csv_path = Path(csv_path)
        self.base_url = "https://www.arcade-museum.com/Videogame"
        
        # URL overrides for games with non-standard slugs
        self.url_overrides = {
            'robotron': 'robotron-2084',
            'bzone': 'battlezone',
            'battle-zone': 'battlezone',
            # Add more as discovered
        }
        
    def construct_url(self, game_title: str, base_url: Optional[str] = None) -> str:
        """
        Construct URL from game title.
        Pattern: /Videogame/{game-title-lowercase-hyphens}
        Examples:
            "Asteroids (rev 2)" → /Videogame/asteroids
            "Donkey Kong (US set 1)" → /Videogame/donkey-kong
        """
        if base_url is None:
            base_url = self.base_url
            
        # Remove parenthetical info
        clean_title = re.sub(r'\([^)]*\)', '', game_title).strip()
        
        # Convert to lowercase and replace spaces with hyphens
        url_slug = clean_title.lower().replace(' ', '-')
        
        # Remove special characters except hyphens
        url_slug = re.sub(r'[^a-z0-9-]', '', url_slug)
        
        # Check for URL overrides (edge cases like robotron → robotron-2084)
        if url_slug in self.url_overrides:
            url_slug = self.url_overrides[url_slug]
        
        # Remove multiple consecutive hyphens
        url_slug = re.sub(r'-+', '-', url_slug).strip('-')
        
        return f"{base_url}/{url_slug}"
    
    def get_url_variations(self, game_title: str) -> List[Dict[str, str]]:
        """
        Generate multiple URL variations to try.
        Returns list of {"source": "...", "url": "...", "pattern": "..."}
        """
        variations = []
        
        # Try arcade-museum.com standard URL
        variations.append({
            "source": "arcade-museum.com",
            "url": self.construct_url(game_title),
            "pattern": "klov"
        })
        
        # Try arcade-museum without hyphens (e.g., battlezone not battle-zone)
        clean_title = re.sub(r'\([^)]*\)', '', game_title).strip()
        no_space_slug = clean_title.lower().replace(' ', '')
        no_space_slug = re.sub(r'[^a-z0-9]', '', no_space_slug)
        variations.append({
            "source": "arcade-museum.com (no spaces)",
            "url": f"{self.base_url}/{no_space_slug}",
            "pattern": "klov"
        })
        
        # Try StrategyWiki
        strategywiki_title = clean_title.replace(' ', '_')
        variations.append({
            "source": "StrategyWiki",
            "url": f"https://strategywiki.org/wiki/{strategywiki_title}",
            "pattern": "strategywiki"
        })
        
        # Try Wikipedia
        wiki_title = clean_title.replace(' ', '_')
        variations.append({
            "source": "Wikipedia",
            "url": f"https://en.wikipedia.org/wiki/{wiki_title}_(video_game)",
            "pattern": "wikipedia"
        })
        
        # Try MobyGames
        moby_slug = clean_title.lower().replace(' ', '-')
        moby_slug = re.sub(r'[^a-z0-9-]', '', moby_slug)
        variations.append({
            "source": "MobyGames",
            "url": f"https://www.mobygames.com/game/{moby_slug}",
            "pattern": "mobygames"
        })
        
        return variations
    
    async def extract_google_search_urls(self, game_title: str) -> List[str]:
        """
        Fetch search results and extract top 10 result URLs.
        Uses Bing search which is more bot-tolerant than DuckDuckGo.
        Returns list of URLs to try for control information.
        """
        clean_title = re.sub(r'\([^)]*\)', '', game_title).strip()
        # Broad query - just game name + arcade, no "controls" to get more varied results
        search_query = f'{clean_title} arcade'
        
        # Use Bing - works with headed browser
        search_url = f"https://www.bing.com/search?q={urllib.parse.quote_plus(search_query)}"
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=False,  # Use headed mode to avoid bot detection
                args=['--disable-blink-features=AutomationControlled']
            )
            
            context = await browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36',
                viewport={'width': 1920, 'height': 1080}
            )
            
            await context.add_init_script("""
                Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            """)
            
            page = await context.new_page()
            
            try:
                print(f"  Searching Bing: {search_query}")
                
                await page.goto(search_url, wait_until='domcontentloaded', timeout=15000)
                await asyncio.sleep(2)
                
                # Bing uses various selectors depending on result type
                urls = []
                
                # Try multiple selector strategies
                selectors_to_try = [
                    '.b_algo h2 a',  # Standard organic results
                    'li.b_algo a[href^="http"]',  # Any http link in result
                    '#b_results .b_algo a',  # Results container
                    'h2 a[href^="http"]'  # Fallback to any h2 link
                ]
                
                for selector in selectors_to_try:
                    links = await page.query_selector_all(selector)
                    
                    if len(links) > 0:
                        for link in links[:25]:  # Try more links - expect many false matches
                            href = await link.get_attribute('href')
                            if href:
                                actual_url = self._decode_bing_url(href)
                                if actual_url and self._is_valid_result_url(actual_url):
                                    if actual_url not in urls:
                                        urls.append(actual_url)
                                        if len(urls) >= 20:  # Get up to 20 URLs
                                            break
                        if len(urls) > 0:
                            break  # Stop trying selectors if we found results
                
                # Fallback: get all cite elements (Bing's displayed URLs)
                if len(urls) < 3:
                    cite_elements = await page.query_selector_all('cite')
                    for cite in cite_elements:
                        text = await cite.inner_text()
                        if text and text.startswith('http'):
                            # Reconstruct URL from displayed cite
                            url = text.split()[0] if ' ' in text else text
                            if self._is_valid_result_url(url) and url not in urls:
                                urls.append(url)
                                if len(urls) >= 10:
                                    break
                
                await browser.close()
                
                print(f"  Found {len(urls)} URLs")
                if len(urls) > 0:
                    print(f"  Sample: {urls[0][:70]}...")
                return urls
                
            except Exception as e:
                print(f"  ERROR: {e}")
                await browser.close()
                return []
    
    def _decode_bing_url(self, bing_url: str) -> Optional[str]:
        """Extract actual target URL from Bing redirect URL."""
        # If it's already a direct URL, return it
        if not 'bing.com' in bing_url:
            return bing_url
        
        try:
            # Bing format: bing.com/ck/a?...&u=a1aHR0cHM6Ly93d3cuZXhhbXBsZS5jb20v&...
            # The 'u' parameter is base64 encoded URL
            parsed = urllib.parse.urlparse(bing_url)
            params = urllib.parse.parse_qs(parsed.query)
            
            if 'u' in params:
                encoded = params['u'][0]
                # Remove 'a1' prefix if present
                if encoded.startswith('a1'):
                    encoded = encoded[2:]
                # Decode base64
                decoded = base64.b64decode(encoded + '==').decode('utf-8')  # Add padding
                # URL decode in case it's double-encoded
                decoded = urllib.parse.unquote(decoded)
                return decoded
            
            return bing_url  # Return original if can't decode
        except:
            return bing_url
    
    def _is_valid_result_url(self, url: str) -> bool:
        """Check if URL is valid for arcade control extraction."""
        if not url or not url.startswith('http'):
            return False
        
        # Only filter out search engines and obviously irrelevant sites
        # Be permissive - we expect many false matches but that's okay
        excluded_domains = [
            'duckduckgo.com', 'bing.com', 'google.com', 'yahoo.com',
            'youtube.com', 'facebook.com', 'twitter.com', 'instagram.com',
            'amazon.com', 'ebay.com', 'walmart.com', 'target.com',
            'linkedin.com', 'indeed.com', 'glassdoor.com',
            'groupon.com', 'yelp.com',
            'birdie.care', 'birdie.com'  # Healthcare company false match
        ]
        
        url_lower = url.lower()
        
        # Only exclude obvious non-game-related sites
        return not any(domain in url_lower for domain in excluded_domains)
    
    async def fetch_page_and_extract_controls(self, url: str, rom_name: str) -> Optional[Dict]:
        """
        Fetch page with Playwright and extract Controls section from HTML text.
        Returns: {"controls_text": str, "full_text": str, "url": str}
        """
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            
            try:
                print(f"  Fetching: {url}")
                await page.goto(url, wait_until='domcontentloaded', timeout=15000)
                await asyncio.sleep(2)  # Let page render
                
                # Get full page text directly from HTML
                full_text = await page.inner_text('body')
                
                # Extract Controls section using regex
                controls_text = self._extract_controls_from_text(full_text)
                
                await browser.close()
                
                return {
                    "controls_text": controls_text,
                    "full_text": full_text,
                    "url": url
                }
                
            except Exception as e:
                print(f"  ERROR fetching page: {e}")
                await browser.close()
                return None
    
    def _extract_controls_from_text(self, text: str) -> Optional[str]:
        """
        Extract control information from page text.
        First tries "Controls:" headers (KLOV format), then searches for control keywords.
        Returns the control details text.
        """
        # Try pattern 1: "Controls:" followed by text on same line
        patterns = [
            r'Controls:\s*([^\n]+)',  # Standard pattern
            r'Control:\s*([^\n]+)',   # Alternate singular form
            r'Controls\s*:\s*([^\n]+)',  # With extra spacing
        ]
        
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                controls_text = match.group(1).strip()
                if controls_text:  # Only if there's actual content
                    print(f"  Extracted controls (header): {controls_text[:100]}...")
                    return controls_text
        
        # Try pattern 2: "Controls" header on own line, details on next lines
        match = re.search(r'Controls\s*\n(.+?)\n(.+?)(?:\n|$)', text, re.IGNORECASE | re.MULTILINE)
        if match:
            controls_text = f"{match.group(1).strip()} {match.group(2).strip()}"
            print(f"  Extracted controls (multi-line): {controls_text[:100]}...")
            return controls_text
        
        # Try pattern 3: Search for control-related keywords anywhere in text
        # Look for sentences/paragraphs mentioning joysticks, buttons, etc.
        control_keywords = [
            r'(joystick[s]?)',
            r'(button[s]?)',
            r'(fire button)',
            r'(paddle[s]?)',
            r'(trackball)',
            r'(spinner)',
            r'(rotary)',
            r'(dial)',
            r'(trigger)',
            r'(4-way|8-way|2-way)',
            r'(player movement)',
            r'(controls? the)',
        ]
        
        # Find all sentences containing control keywords
        for keyword_pattern in control_keywords:
            # Find sentences with control keywords (extract up to 300 chars of context)
            pattern = rf'([^.!?\n]{{0,150}}{keyword_pattern}[^.!?\n]{{0,150}}[.!?\n])'
            matches = re.findall(pattern, text, re.IGNORECASE)
            
            if matches:
                # Combine first 2-3 relevant sentences
                relevant_text = ' '.join([m[0].strip() for m in matches[:3] if len(m[0].strip()) > 20])
                if relevant_text:
                    print(f"  Extracted controls (keyword search): {relevant_text[:100]}...")
                    return relevant_text
        
        print("  WARNING: No controls information found")
        return None
    
    def interpret_controls_llm_prompt(self, controls_text: str, game_title: str, rom_name: str) -> str:
        """
        Generate prompt for LLM to interpret extracted controls text.
        This is the ONLY place LLM is used - interpreting 200 tokens, not 15,000.
        """
        return f"""You are an expert at interpreting arcade game control specifications.

Game: {game_title}
ROM: {rom_name}

Extracted Controls Text:
"{controls_text}"

Parse this text and extract:
1. **Joystick Type**: Choose ONE from: "Joystick 2-way", "Joystick 4-way", "Joystick 8-way", "Dual Joystick", "Rotary", "Spinner", "Dial/Paddle", "Trackball", "Analog Stick", "Button Only", "Other"
2. **Button Count**: Total number of buttons (integer)
3. **Button Functions**: Pipe-delimited list of button function names (e.g., "Jump", "Fire|Thrust|Hyperspace")
4. **Confidence** (0-100): How confident are you in this extraction?
5. **Notes**: Quote the EXACT text from source that supports your extraction

Return ONLY valid JSON (no markdown, no code blocks):
{{
    "joystick_type": "...",
    "button_count": 0,
    "button_functions": "...",
    "confidence": 0,
    "notes": "..."
}}

CRITICAL RULES:
- ONLY extract what is EXPLICITLY stated
- Quote source text in notes
- If uncertain, lower confidence score
- For "Button Only" controls, button_functions should list what each button does
- Use pipe "|" to separate multiple button functions
"""
    
    def parse_llm_response(self, response_text: str) -> Optional[Dict]:
        """
        Parse LLM's JSON response.
        Expected format: {"joystick_type": "...", "button_count": 0, "button_functions": "...", "confidence": 0, "notes": "..."}
        """
        try:
            # Remove markdown code blocks if present
            response_text = response_text.strip()
            if response_text.startswith('```'):
                response_text = re.sub(r'```json\s*|\s*```', '', response_text).strip()
            
            data = json.loads(response_text)
            
            # Validate required fields
            required = ["joystick_type", "button_count", "button_functions", "confidence", "notes"]
            for field in required:
                if field not in data:
                    raise ValueError(f"Missing required field: {field}")
            
            return data
            
        except Exception as e:
            print(f"  ERROR parsing LLM response: {e}")
            print(f"  Response was: {response_text[:200]}...")
            return None
    
    def update_csv(self, rom_name: str, extraction_data: Dict):
        """
        Update CSV with extracted control data.
        Updates fields: control_type, total_buttons, button_functions
        """
        # Read all rows
        rows = []
        fieldnames: Optional[list] = None
        with open(self.csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            fieldnames = list(reader.fieldnames) if reader.fieldnames else None
            for row in reader:
                if row['rom_name'] == rom_name:
                    # Update this row
                    row['control_type'] = extraction_data['joystick_type']
                    row['total_buttons'] = str(extraction_data['button_count'])
                    row['button_functions'] = extraction_data['button_functions']
                    print(f"  ✓ Updated {rom_name}: {extraction_data['joystick_type']}, {extraction_data['button_count']} buttons")
                rows.append(row)
        
        # Write back
        if not fieldnames:
            raise ValueError("Could not read CSV fieldnames")
        
        with open(self.csv_path, 'w', encoding='utf-8', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
    
    async def process_game(self, rom_name: str, game_title: str, llm_response: Optional[str] = None) -> Dict:
        """
        Process a single game: try multiple sources until controls found.
        
        If llm_response is provided, use it directly (for testing).
        Otherwise, return the prompt for YOU (master orchestrator) to send to LLM.
        
        Returns: {
            "status": "success"|"needs_llm"|"failed",
            "llm_prompt": str (if status=="needs_llm"),
            "data": dict (if status=="success"),
            "screenshot_path": str
        }
        """
        print(f"\n{'='*60}")
        print(f"Processing: {game_title} ({rom_name})")
        print(f"{'='*60}")
        
        # Step 1: Try standard URL variations
        url_variations = self.get_url_variations(game_title)
        page_data = None
        successful_source = None
        
        for variation in url_variations:
            print(f"\nTrying {variation['source']}: {variation['url']}")
            page_data = await self.fetch_page_and_extract_controls(variation['url'], rom_name)
            
            if page_data and page_data['controls_text']:
                successful_source = variation['source']
                print(f"✓ Found controls on {successful_source}")
                break
            else:
                print(f"✗ No controls found on {variation['source']}")
        
        # Step 2: If all standard sources failed, try search engine fallback
        if not page_data or not page_data['controls_text']:
            print(f"\n🔍 Falling back to search engine...")
            google_urls = await self.extract_google_search_urls(game_title)
            
            for i, url in enumerate(google_urls, 1):
                print(f"\nTrying search result {i}/{len(google_urls)}: {url[:80]}...")
                page_data = await self.fetch_page_and_extract_controls(url, rom_name)
                
                if page_data and page_data['controls_text']:
                    successful_source = f"Search result #{i}"
                    print(f"✓ Found controls on {successful_source}")
                    break
                else:
                    print(f"✗ No controls found")
        
        # Step 3: If everything failed, return error
        if not page_data or not page_data['controls_text']:
            return {
                "status": "failed",
                "error": f"Could not extract controls from any source (tried {len(url_variations)} standard sites + search engine)",
                "attempts": [v['source'] for v in url_variations] + ["Search engine (up to 20 results)"]
            }
        
        # Step 3: Generate LLM prompt
        llm_prompt = self.interpret_controls_llm_prompt(
            page_data['controls_text'],
            game_title,
            rom_name
        )
        
        # If LLM response provided, parse and update CSV
        if llm_response:
            extraction_data = self.parse_llm_response(llm_response)
            
            if extraction_data:
                # Step 4: Update CSV
                self.update_csv(rom_name, extraction_data)
                
                return {
                    "status": "success",
                    "data": extraction_data,
                    "url": page_data['url'],
                    "source": successful_source
                }
            else:
                return {
                    "status": "failed",
                    "error": "Could not parse LLM response",
                    "raw_response": llm_response
                }
        
        else:
            # Return prompt for master orchestrator to handle
            return {
                "status": "needs_llm",
                "llm_prompt": llm_prompt,
                "controls_text": page_data['controls_text'],
                "url": page_data['url'],
                "source": successful_source
            }
    
    async def process_batch(self, batch_size: int = 10, start_index: int = 0):
        """
        Process a batch of games.
        Returns list of games that need LLM interpretation.
        """
        # Load arcade games from CSV
        games = []
        with open(self.csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row['system'] == 'arcade' and not row['control_type']:
                    games.append({
                        'rom_name': row['rom_name'],
                        'game_title': row['game_title']
                    })
        
        print(f"\nFound {len(games)} arcade games without control data")
        
        # Process batch
        batch = games[start_index:start_index + batch_size]
        print(f"Processing batch: {start_index} to {start_index + len(batch)}")
        
        results = []
        for game in batch:
            result = await self.process_game(game['rom_name'], game['game_title'])
            results.append({
                'rom_name': game['rom_name'],
                'game_title': game['game_title'],
                **result
            })
        
        return results


# ============================================================================
# MAIN ENTRY POINTS
# ============================================================================

async def process_single_game(rom_name: str, game_title: str, csv_path: str, llm_response: Optional[str] = None):
    """Process a single game"""
    extractor = ArcadeControlExtractor(csv_path)
    result = await extractor.process_game(rom_name, game_title, llm_response)
    return result


async def process_batch_games(batch_size: int, start_index: int, csv_path: str):
    """Process a batch of games"""
    extractor = ArcadeControlExtractor(csv_path)
    results = await extractor.process_batch(batch_size, start_index)
    return results


def main():
    """CLI interface"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Agentic Arcade Control Scraper')
    parser.add_argument('--csv', type=str, default='../master_rom_inventory.csv', help='Path to CSV file')
    parser.add_argument('--mode', choices=['single', 'batch'], default='batch', help='Processing mode')
    parser.add_argument('--rom', type=str, help='ROM name (for single mode)')
    parser.add_argument('--title', type=str, help='Game title (for single mode)')
    parser.add_argument('--batch-size', type=int, default=10, help='Batch size')
    parser.add_argument('--start', type=int, default=0, help='Start index for batch')
    parser.add_argument('--llm-response', type=str, help='LLM response JSON (for testing)')
    
    args = parser.parse_args()
    
    if args.mode == 'single':
        if not args.rom or not args.title:
            print("ERROR: --rom and --title required for single mode")
            sys.exit(1)
        
        result = asyncio.run(process_single_game(args.rom, args.title, args.csv, args.llm_response))
        print("\nResult:")
        print(json.dumps(result, indent=2))
    
    else:  # batch mode
        results = asyncio.run(process_batch_games(args.batch_size, args.start, args.csv))
        
        # Save results
        output_file = f"batch_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, indent=2)
        
        print(f"\n✓ Saved results to: {output_file}")
        
        # Print summary
        needs_llm = [r for r in results if r['status'] == 'needs_llm']
        success = [r for r in results if r['status'] == 'success']
        failed = [r for r in results if r['status'] == 'failed']
        
        print(f"\nSummary:")
        print(f"  Needs LLM: {len(needs_llm)}")
        print(f"  Success: {len(success)}")
        print(f"  Failed: {len(failed)}")
        
        if needs_llm:
            print(f"\nNext: Send LLM prompts to master orchestrator")
            print(f"Games needing interpretation:")
            for game in needs_llm:
                print(f"  - {game['rom_name']}: {game['game_title']}")


if __name__ == '__main__':
    main()
