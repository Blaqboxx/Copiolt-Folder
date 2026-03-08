"""
Web Scraper Tool
A powerful, easy-to-use web scraping utility for extracting data from websites.
"""

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import json
import csv
import time
import re
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass, asdict
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s | %(levelname)-8s | %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


@dataclass
class ScrapedData:
    """Container for scraped data with metadata"""
    url: str
    title: str
    timestamp: str
    data: Dict[str, Any]
    
    def to_dict(self) -> Dict:
        return asdict(self)


class WebScraper:
    """
    A versatile web scraper for extracting data from websites.
    
    Features:
    - Extract text, links, images, tables
    - Handle pagination
    - Rate limiting to avoid blocks
    - Export to JSON/CSV
    - Custom selectors (CSS/XPath-like)
    """
    
    def __init__(
        self,
        delay: float = 1.0,
        timeout: int = 30,
        max_retries: int = 3,
        user_agent: Optional[str] = None
    ):
        """
        Initialize the scraper.
        
        Args:
            delay: Seconds to wait between requests (rate limiting)
            timeout: Request timeout in seconds
            max_retries: Number of retry attempts for failed requests
            user_agent: Custom user agent string
        """
        self.delay = delay
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        
        # Set default headers to look like a real browser
        self.session.headers.update({
            'User-Agent': user_agent or (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            ),
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'DNT': '1',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
        self._last_request_time = 0
        
    def _rate_limit(self):
        """Enforce rate limiting between requests"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last_request_time = time.time()
    
    def fetch(self, url: str, method: str = 'GET', **kwargs) -> Optional[BeautifulSoup]:
        """
        Fetch a URL and return parsed BeautifulSoup object.
        
        Args:
            url: The URL to fetch
            method: HTTP method (GET, POST, etc.)
            **kwargs: Additional arguments for requests
            
        Returns:
            BeautifulSoup object or None if failed
        """
        self._rate_limit()
        
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Fetching: {url}")
                response = self.session.request(
                    method, 
                    url, 
                    timeout=self.timeout,
                    **kwargs
                )
                response.raise_for_status()
                
                return BeautifulSoup(response.text, 'html.parser')
                
            except requests.RequestException as e:
                logger.warning(f"Attempt {attempt + 1}/{self.max_retries} failed: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                    
        logger.error(f"Failed to fetch {url} after {self.max_retries} attempts")
        return None
    
    def extract_text(
        self, 
        soup: BeautifulSoup, 
        selector: str,
        all_matches: bool = False
    ) -> Union[str, List[str]]:
        """
        Extract text content using CSS selector.
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector
            all_matches: If True, return all matches; else first match
            
        Returns:
            Text content or list of text contents
        """
        if all_matches:
            elements = soup.select(selector)
            return [el.get_text(strip=True) for el in elements]
        else:
            element = soup.select_one(selector)
            return element.get_text(strip=True) if element else ""
    
    def extract_links(
        self, 
        soup: BeautifulSoup, 
        selector: str = 'a',
        base_url: Optional[str] = None,
        filter_pattern: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """
        Extract links from the page.
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector for link elements
            base_url: Base URL for resolving relative links
            filter_pattern: Regex pattern to filter URLs
            
        Returns:
            List of dicts with 'url' and 'text' keys
        """
        links = []
        for element in soup.select(selector):
            href = element.get('href', '')
            if not href or href.startswith('#') or href.startswith('javascript:'):
                continue
                
            # Resolve relative URLs
            if base_url:
                href = urljoin(base_url, href)
            
            # Apply filter pattern
            if filter_pattern and not re.search(filter_pattern, href):
                continue
                
            links.append({
                'url': href,
                'text': element.get_text(strip=True)
            })
            
        return links
    
    def extract_images(
        self, 
        soup: BeautifulSoup, 
        selector: str = 'img',
        base_url: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """
        Extract image URLs from the page.
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector for image elements
            base_url: Base URL for resolving relative links
            
        Returns:
            List of dicts with 'src' and 'alt' keys
        """
        images = []
        for img in soup.select(selector):
            src = img.get('src', '') or img.get('data-src', '')
            if not src:
                continue
                
            if base_url:
                src = urljoin(base_url, src)
                
            images.append({
                'src': src,
                'alt': img.get('alt', '')
            })
            
        return images
    
    def extract_table(
        self, 
        soup: BeautifulSoup, 
        selector: str = 'table',
        headers: Optional[List[str]] = None
    ) -> List[Dict[str, str]]:
        """
        Extract data from an HTML table.
        
        Args:
            soup: BeautifulSoup object
            selector: CSS selector for the table
            headers: Optional list of header names to use
            
        Returns:
            List of dicts representing table rows
        """
        table = soup.select_one(selector)
        if not table:
            return []
            
        rows = []
        
        # Get headers from first row or thead
        if headers is None:
            header_row = table.select_one('thead tr') or table.select_one('tr')
            if header_row:
                headers = [th.get_text(strip=True) for th in header_row.select('th, td')]
        
        # Get data rows
        data_rows = table.select('tbody tr') or table.select('tr')[1:]
        
        for row in data_rows:
            cells = [td.get_text(strip=True) for td in row.select('td')]
            if cells and headers:
                # Pad cells or headers if lengths don't match
                while len(cells) < len(headers):
                    cells.append('')
                rows.append(dict(zip(headers[:len(cells)], cells)))
            elif cells:
                rows.append({'col_' + str(i): cell for i, cell in enumerate(cells)})
                
        return rows
    
    def extract_meta(self, soup: BeautifulSoup) -> Dict[str, str]:
        """
        Extract meta tags from the page.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            Dict of meta tag names/properties to content
        """
        meta = {}
        
        # Title
        title = soup.find('title')
        if title:
            meta['title'] = title.get_text(strip=True)
            
        # Meta tags
        for tag in soup.find_all('meta'):
            name = tag.get('name', '') or tag.get('property', '')
            content = tag.get('content', '')
            if name and content:
                meta[name] = content
                
        return meta
    
    def extract_structured_data(
        self, 
        soup: BeautifulSoup
    ) -> List[Dict]:
        """
        Extract JSON-LD structured data from the page.
        
        Args:
            soup: BeautifulSoup object
            
        Returns:
            List of parsed JSON-LD objects
        """
        structured_data = []
        for script in soup.select('script[type="application/ld+json"]'):
            try:
                data = json.loads(script.string)
                structured_data.append(data)
            except (json.JSONDecodeError, TypeError):
                pass
        return structured_data
    
    def scrape_page(
        self,
        url: str,
        config: Dict[str, Any]
    ) -> Optional[ScrapedData]:
        """
        Scrape a page using a configuration dict.
        
        Args:
            url: URL to scrape
            config: Dict with extraction rules, e.g.:
                {
                    'title': {'selector': 'h1', 'type': 'text'},
                    'links': {'selector': 'a.product-link', 'type': 'links'},
                    'prices': {'selector': '.price', 'type': 'text', 'all': True},
                    'table': {'selector': 'table.data', 'type': 'table'}
                }
                
        Returns:
            ScrapedData object or None if failed
        """
        soup = self.fetch(url)
        if not soup:
            return None
            
        data = {}
        
        for field, rules in config.items():
            selector = rules.get('selector', '')
            extract_type = rules.get('type', 'text')
            all_matches = rules.get('all', False)
            
            if extract_type == 'text':
                data[field] = self.extract_text(soup, selector, all_matches)
            elif extract_type == 'links':
                data[field] = self.extract_links(soup, selector, url)
            elif extract_type == 'images':
                data[field] = self.extract_images(soup, selector, url)
            elif extract_type == 'table':
                headers = rules.get('headers')
                data[field] = self.extract_table(soup, selector, headers)
            elif extract_type == 'attr':
                attr_name = rules.get('attr', 'href')
                elements = soup.select(selector) if all_matches else [soup.select_one(selector)]
                values = [el.get(attr_name, '') for el in elements if el]
                data[field] = values if all_matches else (values[0] if values else '')
            elif extract_type == 'html':
                element = soup.select_one(selector)
                data[field] = str(element) if element else ''
                
        # Get page title
        title_tag = soup.find('title')
        title = title_tag.get_text(strip=True) if title_tag else url
        
        return ScrapedData(
            url=url,
            title=title,
            timestamp=datetime.now().isoformat(),
            data=data
        )
    
    def scrape_multiple(
        self,
        urls: List[str],
        config: Dict[str, Any],
        continue_on_error: bool = True
    ) -> List[ScrapedData]:
        """
        Scrape multiple pages with the same configuration.
        
        Args:
            urls: List of URLs to scrape
            config: Extraction configuration (same format as scrape_page)
            continue_on_error: If True, continue scraping if one page fails
            
        Returns:
            List of ScrapedData objects
        """
        results = []
        
        for i, url in enumerate(urls):
            logger.info(f"Scraping {i+1}/{len(urls)}: {url}")
            
            try:
                result = self.scrape_page(url, config)
                if result:
                    results.append(result)
            except Exception as e:
                logger.error(f"Error scraping {url}: {e}")
                if not continue_on_error:
                    raise
                    
        return results
    
    def crawl(
        self,
        start_url: str,
        config: Dict[str, Any],
        max_pages: int = 10,
        link_selector: str = 'a',
        link_pattern: Optional[str] = None,
        same_domain: bool = True
    ) -> List[ScrapedData]:
        """
        Crawl a website following links and scraping pages.
        
        Args:
            start_url: Starting URL
            config: Extraction configuration
            max_pages: Maximum number of pages to scrape
            link_selector: CSS selector for links to follow
            link_pattern: Regex pattern to filter links
            same_domain: Only follow links to the same domain
            
        Returns:
            List of ScrapedData objects
        """
        visited = set()
        to_visit = [start_url]
        results = []
        
        start_domain = urlparse(start_url).netloc
        
        while to_visit and len(results) < max_pages:
            url = to_visit.pop(0)
            
            if url in visited:
                continue
                
            visited.add(url)
            
            soup = self.fetch(url)
            if not soup:
                continue
                
            # Scrape the page
            result = self.scrape_page(url, config)
            if result:
                results.append(result)
                
            # Find new links
            links = self.extract_links(soup, link_selector, url, link_pattern)
            
            for link in links:
                link_url = link['url']
                
                # Check domain
                if same_domain:
                    link_domain = urlparse(link_url).netloc
                    if link_domain != start_domain:
                        continue
                        
                if link_url not in visited and link_url not in to_visit:
                    to_visit.append(link_url)
                    
            logger.info(f"Scraped {len(results)}/{max_pages}, {len(to_visit)} URLs in queue")
            
        return results


class DataExporter:
    """Export scraped data to various formats"""
    
    @staticmethod
    def to_json(data: List[ScrapedData], filepath: str, indent: int = 2):
        """Export to JSON file"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump([d.to_dict() for d in data], f, indent=indent, ensure_ascii=False)
        logger.info(f"Exported {len(data)} records to {filepath}")
    
    @staticmethod
    def to_csv(data: List[ScrapedData], filepath: str, flatten: bool = True):
        """Export to CSV file"""
        if not data:
            return
            
        rows = []
        for item in data:
            row = {
                'url': item.url,
                'title': item.title,
                'timestamp': item.timestamp
            }
            
            if flatten:
                # Flatten nested data
                for key, value in item.data.items():
                    if isinstance(value, (list, dict)):
                        row[key] = json.dumps(value)
                    else:
                        row[key] = value
            else:
                row['data'] = json.dumps(item.data)
                        
            rows.append(row)
            
        if rows:
            with open(filepath, 'w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)
            logger.info(f"Exported {len(data)} records to {filepath}")
    
    @staticmethod
    def to_excel(data: List[ScrapedData], filepath: str):
        """Export to Excel file (requires openpyxl)"""
        try:
            import openpyxl
            from openpyxl import Workbook
        except ImportError:
            logger.error("openpyxl not installed. Run: pip install openpyxl")
            return
            
        wb = Workbook()
        ws = wb.active
        ws.title = "Scraped Data"
        
        if not data:
            wb.save(filepath)
            return
            
        # Create headers
        first_item = data[0]
        headers = ['url', 'title', 'timestamp'] + list(first_item.data.keys())
        ws.append(headers)
        
        # Add data rows
        for item in data:
            row = [item.url, item.title, item.timestamp]
            for key in first_item.data.keys():
                value = item.data.get(key, '')
                if isinstance(value, (list, dict)):
                    value = json.dumps(value)
                row.append(value)
            ws.append(row)
            
        wb.save(filepath)
        logger.info(f"Exported {len(data)} records to {filepath}")


# Example usage and quick-start functions
def quick_scrape(url: str, selectors: Dict[str, str]) -> Dict[str, Any]:
    """
    Quick one-liner scrape function.
    
    Args:
        url: URL to scrape
        selectors: Dict of field names to CSS selectors
        
    Returns:
        Dict of extracted data
        
    Example:
        data = quick_scrape('https://example.com', {
            'title': 'h1',
            'description': '.description',
            'price': '.price'
        })
    """
    scraper = WebScraper()
    soup = scraper.fetch(url)
    
    if not soup:
        return {}
        
    result = {}
    for field, selector in selectors.items():
        result[field] = scraper.extract_text(soup, selector)
        
    return result


def scrape_all_links(url: str, selector: str = 'a') -> List[Dict[str, str]]:
    """Get all links from a page"""
    scraper = WebScraper()
    soup = scraper.fetch(url)
    return scraper.extract_links(soup, selector, url) if soup else []


def scrape_table(url: str, selector: str = 'table') -> List[Dict]:
    """Extract table data from a page"""
    scraper = WebScraper()
    soup = scraper.fetch(url)
    return scraper.extract_table(soup, selector) if soup else []


if __name__ == '__main__':
    # Demo/test
    print("=" * 60)
    print("Web Scraper Tool - Quick Test")
    print("=" * 60)
    
    # Test with a simple page
    scraper = WebScraper(delay=0.5)
    
    test_url = "https://httpbin.org/html"
    soup = scraper.fetch(test_url)
    
    if soup:
        print(f"\nFetched: {test_url}")
        print(f"Title: {scraper.extract_text(soup, 'h1')}")
        print(f"Paragraphs: {len(soup.find_all('p'))}")
        print("\nScraper is working correctly!")
    else:
        print("Could not fetch test page")
