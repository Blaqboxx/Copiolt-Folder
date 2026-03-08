"""
Web Scraper - Usage Examples
Run these examples to see the scraper in action.
"""

from scraper import WebScraper, DataExporter, quick_scrape, scrape_all_links, scrape_table
import json


def example_1_quick_scrape():
    """Quick one-liner scraping"""
    print("\n" + "="*60)
    print("Example 1: Quick Scrape")
    print("="*60)
    
    data = quick_scrape('https://httpbin.org/html', {
        'heading': 'h1',
        'paragraph': 'p'
    })
    
    print(f"Heading: {data.get('heading', 'N/A')}")
    print(f"First paragraph: {data.get('paragraph', 'N/A')[:100]}...")


def example_2_extract_links():
    """Extract all links from a page"""
    print("\n" + "="*60)
    print("Example 2: Extract Links")
    print("="*60)
    
    links = scrape_all_links('https://httpbin.org/')
    
    print(f"Found {len(links)} links:")
    for link in links[:5]:
        print(f"  - {link['text']}: {link['url']}")
    if len(links) > 5:
        print(f"  ... and {len(links) - 5} more")


def example_3_full_scraper():
    """Use the full WebScraper class"""
    print("\n" + "="*60)
    print("Example 3: Full Scraper with Config")
    print("="*60)
    
    scraper = WebScraper(delay=0.5)
    
    config = {
        'title': {'selector': 'h1', 'type': 'text'},
        'paragraphs': {'selector': 'p', 'type': 'text', 'all': True},
        'links': {'selector': 'a', 'type': 'links'},
    }
    
    result = scraper.scrape_page('https://httpbin.org/html', config)
    
    if result:
        print(f"URL: {result.url}")
        print(f"Title: {result.title}")
        print(f"Extracted title: {result.data['title']}")
        print(f"Paragraphs found: {len(result.data['paragraphs'])}")


def example_4_meta_extraction():
    """Extract meta tags and structured data"""
    print("\n" + "="*60)
    print("Example 4: Meta Tag Extraction")
    print("="*60)
    
    scraper = WebScraper()
    soup = scraper.fetch('https://www.python.org')
    
    if soup:
        meta = scraper.extract_meta(soup)
        print("Meta tags found:")
        for key, value in list(meta.items())[:5]:
            print(f"  {key}: {value[:50]}..." if len(str(value)) > 50 else f"  {key}: {value}")


def example_5_export_data():
    """Export scraped data to files"""
    print("\n" + "="*60)
    print("Example 5: Export to JSON/CSV")
    print("="*60)
    
    scraper = WebScraper(delay=0.5)
    
    config = {
        'title': {'selector': 'h1', 'type': 'text'},
        'content': {'selector': 'p', 'type': 'text'},
    }
    
    # Scrape a few pages
    urls = [
        'https://httpbin.org/html',
    ]
    
    results = scraper.scrape_multiple(urls, config)
    
    if results:
        # Export to JSON
        DataExporter.to_json(results, 'output_example.json')
        print("Saved to output_example.json")
        
        # Export to CSV
        DataExporter.to_csv(results, 'output_example.csv')
        print("Saved to output_example.csv")


def example_6_custom_headers():
    """Using custom headers and authentication"""
    print("\n" + "="*60)
    print("Example 6: Custom Headers")
    print("="*60)
    
    scraper = WebScraper()
    
    # Add custom headers
    scraper.session.headers.update({
        'Authorization': 'Bearer YOUR_TOKEN_HERE',
        'X-Custom-Header': 'custom-value'
    })
    
    # Make request with custom data
    soup = scraper.fetch(
        'https://httpbin.org/headers',
        method='GET'
    )
    
    if soup:
        print("Response received with custom headers")
        # httpbin.org/headers returns JSON showing your headers
        print(soup.get_text()[:200])


def example_7_handle_pagination():
    """Handle paginated content"""
    print("\n" + "="*60)
    print("Example 7: Pagination Pattern")
    print("="*60)
    
    scraper = WebScraper(delay=1.0)
    all_items = []
    
    # Example pagination pattern
    base_url = 'https://httpbin.org/anything?page={}'
    
    for page in range(1, 3):  # First 2 pages
        url = base_url.format(page)
        soup = scraper.fetch(url)
        
        if soup:
            # Extract items from this page
            print(f"Fetched page {page}")
            # items = scraper.extract_text(soup, '.item', all_matches=True)
            # all_items.extend(items)
    
    print(f"Pagination demo complete")


if __name__ == '__main__':
    print("╔═══════════════════════════════════════════════════════════╗")
    print("║            WEB SCRAPER - USAGE EXAMPLES                   ║")
    print("╚═══════════════════════════════════════════════════════════╝")
    
    # Run examples
    try:
        example_1_quick_scrape()
        example_2_extract_links()
        example_3_full_scraper()
        example_4_meta_extraction()
        example_5_export_data()
        # example_6_custom_headers()  # Uncomment if you want to test
        # example_7_handle_pagination()  # Uncomment if you want to test
        
    except Exception as e:
        print(f"\nError running examples: {e}")
        print("Make sure you have internet connection and dependencies installed.")
    
    print("\n" + "="*60)
    print("Examples complete! Check the generated output files.")
    print("="*60)
