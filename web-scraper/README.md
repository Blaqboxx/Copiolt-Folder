# Web Scraper Tool

A powerful, easy-to-use Python web scraper for extracting data from websites that don't have APIs.

## Features

- **Extract text, links, images, tables** using CSS selectors
- **Crawl websites** following links automatically
- **Rate limiting** to avoid getting blocked
- **Export to JSON, CSV, Excel**
- **Command-line interface** for quick scraping
- **Python API** for integration into your projects

## Installation

```bash
cd web-scraper
pip install -r requirements.txt
```

## Quick Start

### Command Line

```bash
# Extract text from a page
python cli.py https://example.com --text "h1" --text ".description"

# Get all links
python cli.py https://example.com --links --output links.json

# Extract table data
python cli.py https://example.com --table "table.data" --output table.csv

# Crawl a website (up to 10 pages)
python cli.py https://example.com --crawl --max-pages 10 --output results.json
```

### Python API

```python
from scraper import WebScraper, quick_scrape, scrape_table

# Quick one-liner
data = quick_scrape('https://example.com', {
    'title': 'h1',
    'description': '.description',
    'price': '.price'
})
print(data)

# Full scraper with more control
scraper = WebScraper(delay=1.0)  # 1 second between requests

# Fetch and parse a page
soup = scraper.fetch('https://example.com')

# Extract specific elements
title = scraper.extract_text(soup, 'h1')
all_links = scraper.extract_links(soup, 'a', 'https://example.com')
images = scraper.extract_images(soup, 'img')
table_data = scraper.extract_table(soup, 'table.data')

# Scrape with a config
config = {
    'title': {'selector': 'h1', 'type': 'text'},
    'prices': {'selector': '.price', 'type': 'text', 'all': True},
    'products': {'selector': 'table.products', 'type': 'table'}
}

result = scraper.scrape_page('https://example.com/products', config)
print(result.data)
```

## Configuration Format

Create a JSON config file for reusable extraction rules:

```json
{
    "title": {
        "selector": "h1",
        "type": "text"
    },
    "all_prices": {
        "selector": ".price",
        "type": "text",
        "all": true
    },
    "links": {
        "selector": "a.product",
        "type": "links"
    },
    "image_url": {
        "selector": "img.main",
        "type": "attr",
        "attr": "src"
    },
    "data_table": {
        "selector": "table#data",
        "type": "table"
    }
}
```

### Extraction Types

| Type | Description | Options |
|------|-------------|---------|
| `text` | Extract text content | `all: true` for multiple matches |
| `links` | Extract href URLs and link text | - |
| `images` | Extract image src URLs and alt text | - |
| `table` | Extract table rows as dicts | `headers: ["col1", "col2"]` |
| `attr` | Extract an HTML attribute | `attr: "data-id"` |
| `html` | Get raw HTML content | - |

## CLI Options

```
python cli.py URL [options]

Extraction:
  --text SELECTOR, -t    Extract text (can use multiple times)
  --links, -l            Extract all links
  --images, -i           Extract all images
  --table SELECTOR       Extract table data
  --meta, -m             Extract meta tags

Output:
  --output FILE, -o      Save to file (.json, .csv, .xlsx)
  --format FORMAT        Force output format
  --pretty               Pretty print JSON

Crawling:
  --crawl                Follow links and crawl site
  --max-pages N          Maximum pages to crawl (default: 10)
  --link-pattern REGEX   Only follow links matching pattern

Request Settings:
  --delay SECONDS        Delay between requests (default: 1.0)
  --timeout SECONDS      Request timeout (default: 30)
  --user-agent STRING    Custom User-Agent header
```

## Examples

### Scrape Product Prices

```python
from scraper import WebScraper, DataExporter

scraper = WebScraper(delay=0.5)

config = {
    'name': {'selector': '.product-name', 'type': 'text'},
    'price': {'selector': '.price', 'type': 'text'},
    'rating': {'selector': '.rating', 'type': 'text'},
}

# Scrape multiple product pages
urls = [
    'https://shop.example.com/product/1',
    'https://shop.example.com/product/2',
    'https://shop.example.com/product/3',
]

results = scraper.scrape_multiple(urls, config)

# Export to Excel
DataExporter.to_excel(results, 'products.xlsx')
```

### Crawl a Blog

```python
from scraper import WebScraper

scraper = WebScraper(delay=1.0)

config = {
    'title': {'selector': 'article h1', 'type': 'text'},
    'date': {'selector': '.post-date', 'type': 'text'},
    'content': {'selector': 'article .content', 'type': 'text'},
}

# Crawl blog posts
results = scraper.crawl(
    'https://blog.example.com',
    config,
    max_pages=20,
    link_pattern=r'/post/\d+',
    same_domain=True
)

for post in results:
    print(f"{post.data['date']}: {post.data['title']}")
```

### Extract API Data from HTML

```python
from scraper import WebScraper

scraper = WebScraper()
soup = scraper.fetch('https://example.com/data')

# Get JSON-LD structured data
structured = scraper.extract_structured_data(soup)
print(structured)

# Get data from script tags
script = soup.select_one('script#__NEXT_DATA__')
if script:
    import json
    data = json.loads(script.string)
    print(data)
```

## Tips for Avoiding Blocks

1. **Use delays**: Set `delay=1.0` or higher between requests
2. **Rotate User-Agents**: Change user agent periodically
3. **Respect robots.txt**: Check site rules before scraping
4. **Handle errors gracefully**: The scraper has built-in retries
5. **Don't overload servers**: Keep max_pages reasonable

## License

MIT License - Feel free to use for any project.
