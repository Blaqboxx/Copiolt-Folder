"""
Web Scraper CLI
Command-line interface for the web scraper tool.
"""

import argparse
import json
import sys
from pathlib import Path
from scraper import WebScraper, DataExporter, quick_scrape, scrape_all_links, scrape_table


def main():
    parser = argparse.ArgumentParser(
        description='Web Scraper Tool - Extract data from websites',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Quick text extraction
  python cli.py https://example.com --text "h1" --text ".description"
  
  # Extract all links
  python cli.py https://example.com --links
  
  # Extract table data
  python cli.py https://example.com --table "table.data"
  
  # Extract with config file
  python cli.py https://example.com --config config.json --output data.json
  
  # Crawl multiple pages
  python cli.py https://example.com --crawl --max-pages 10 --output results.json
        """
    )
    
    parser.add_argument('url', help='URL to scrape')
    
    # Extraction options
    parser.add_argument('--text', '-t', action='append', metavar='SELECTOR',
                        help='CSS selector for text extraction (can use multiple times)')
    parser.add_argument('--links', '-l', action='store_true',
                        help='Extract all links from the page')
    parser.add_argument('--link-selector', default='a',
                        help='CSS selector for links (default: a)')
    parser.add_argument('--images', '-i', action='store_true',
                        help='Extract all images from the page')
    parser.add_argument('--table', metavar='SELECTOR',
                        help='CSS selector for table to extract')
    parser.add_argument('--meta', '-m', action='store_true',
                        help='Extract meta tags')
    
    # Config file
    parser.add_argument('--config', '-c', metavar='FILE',
                        help='JSON config file with extraction rules')
    
    # Crawling options
    parser.add_argument('--crawl', action='store_true',
                        help='Crawl the website following links')
    parser.add_argument('--max-pages', type=int, default=10,
                        help='Maximum pages to crawl (default: 10)')
    parser.add_argument('--link-pattern', metavar='REGEX',
                        help='Regex pattern to filter links when crawling')
    
    # Output options
    parser.add_argument('--output', '-o', metavar='FILE',
                        help='Output file (supports .json, .csv, .xlsx)')
    parser.add_argument('--format', '-f', choices=['json', 'csv', 'excel'],
                        help='Output format (auto-detected from file extension)')
    parser.add_argument('--pretty', action='store_true',
                        help='Pretty print JSON output')
    
    # Request options
    parser.add_argument('--delay', type=float, default=1.0,
                        help='Delay between requests in seconds (default: 1.0)')
    parser.add_argument('--timeout', type=int, default=30,
                        help='Request timeout in seconds (default: 30)')
    parser.add_argument('--user-agent', metavar='STRING',
                        help='Custom User-Agent header')
    
    args = parser.parse_args()
    
    # Initialize scraper
    scraper = WebScraper(
        delay=args.delay,
        timeout=args.timeout,
        user_agent=args.user_agent
    )
    
    results = []
    
    # Load config if provided
    if args.config:
        with open(args.config, 'r') as f:
            config = json.load(f)
    else:
        config = {}
    
    # Build config from CLI arguments
    if args.text:
        for i, selector in enumerate(args.text):
            config[f'text_{i}'] = {'selector': selector, 'type': 'text'}
    
    if args.links:
        config['links'] = {'selector': args.link_selector, 'type': 'links'}
        
    if args.images:
        config['images'] = {'selector': 'img', 'type': 'images'}
        
    if args.table:
        config['table'] = {'selector': args.table, 'type': 'table'}
        
    if args.meta:
        # Fetch and extract meta separately
        soup = scraper.fetch(args.url)
        if soup:
            meta = scraper.extract_meta(soup)
            print(json.dumps(meta, indent=2))
        return
    
    # Perform scraping
    if args.crawl:
        from scraper import ScrapedData
        if not config:
            # Default config for crawling
            config = {
                'title': {'selector': 'h1', 'type': 'text'},
                'description': {'selector': 'meta[name="description"]', 'type': 'attr', 'attr': 'content'}
            }
        results = scraper.crawl(
            args.url,
            config,
            max_pages=args.max_pages,
            link_pattern=args.link_pattern
        )
    elif config:
        result = scraper.scrape_page(args.url, config)
        if result:
            results = [result]
    else:
        # No specific extraction, just fetch and show basic info
        soup = scraper.fetch(args.url)
        if soup:
            title = soup.find('title')
            print(f"Title: {title.get_text(strip=True) if title else 'N/A'}")
            print(f"Links: {len(soup.find_all('a'))}")
            print(f"Images: {len(soup.find_all('img'))}")
            print(f"Tables: {len(soup.find_all('table'))}")
            print(f"Paragraphs: {len(soup.find_all('p'))}")
        return
    
    # Output results
    if not results:
        print("No data extracted")
        return
        
    if args.output:
        output_path = Path(args.output)
        ext = output_path.suffix.lower()
        
        if ext == '.json' or args.format == 'json':
            DataExporter.to_json(results, args.output, indent=2 if args.pretty else None)
        elif ext == '.csv' or args.format == 'csv':
            DataExporter.to_csv(results, args.output)
        elif ext in ['.xlsx', '.xls'] or args.format == 'excel':
            DataExporter.to_excel(results, args.output)
        else:
            # Default to JSON
            DataExporter.to_json(results, args.output)
            
        print(f"Saved {len(results)} records to {args.output}")
    else:
        # Print to stdout
        indent = 2 if args.pretty else None
        for result in results:
            print(json.dumps(result.to_dict(), indent=indent, ensure_ascii=False))


if __name__ == '__main__':
    main()
