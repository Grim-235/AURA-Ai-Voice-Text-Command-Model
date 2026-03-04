"""
Web Action Handler

Handles web-related operations:
- Web search
- URL opening
- File downloads
- Weather and news fetching
"""

import json
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from actions.models import ActionResult
from utils.logger import get_logger

logger = get_logger(__name__)


class WebActionHandler:
    """
    Handler for web-related actions.
    
    Supports multiple search engines and browsers.
    """
    
    def __init__(self, config):
        self.config = config
        self.web_config = config.web
        self.default_browser = self.web_config.default_browser
        self.download_dir = Path(self.web_config.download_directory).expanduser()
    
    def web_search(self, query: str, engine: str = "google", num_results: int = 5, **kwargs) -> ActionResult:
        """
        Perform a web search.
        
        Args:
            query: Search query
            engine: Search engine (google, bing, duckduckgo)
            num_results: Number of results to return
            
        Returns:
            ActionResult with search results
        """
        try:
            encoded_query = quote_plus(query)
            
            if engine.lower() == "google":
                search_url = f"https://www.google.com/search?q={encoded_query}"
                results = self._scrape_google(query, num_results)
            elif engine.lower() == "bing":
                search_url = f"https://www.bing.com/search?q={encoded_query}"
                results = self._scrape_bing(query, num_results)
            elif engine.lower() == "duckduckgo":
                search_url = f"https://duckduckgo.com/?q={encoded_query}"
                results = []
            else:
                search_url = f"https://www.google.com/search?q={encoded_query}"
                results = []
            
            # Open browser with search
            webbrowser.open(search_url)
            
            return ActionResult(
                success=True,
                message=f"Searching for '{query}'",
                data={
                    "query": query,
                    "engine": engine,
                    "url": search_url,
                    "results": results
                }
            )
            
        except Exception as e:
            logger.error(f"Web search failed: {e}")
            return ActionResult(
                success=False,
                message=f"Search failed: {str(e)}"
            )
    
    def _scrape_google(self, query: str, num_results: int) -> List[Dict]:
        """Scrape Google search results (basic implementation)."""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            url = f"https://www.google.com/search?q={quote_plus(query)}"
            
            response = requests.get(url, headers=headers, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            results = []
            for g in soup.find_all('div', class_='g')[:num_results]:
                anchors = g.find_all('a')
                if anchors:
                    link = anchors[0]['href']
                    title = g.find('h3')
                    title_text = title.text if title else "No title"
                    
                    results.append({
                        "title": title_text,
                        "url": link,
                        "snippet": ""
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Google scraping failed: {e}")
            return []
    
    def _scrape_bing(self, query: str, num_results: int) -> List[Dict]:
        """Scrape Bing search results."""
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            url = f"https://www.bing.com/search?q={quote_plus(query)}"
            
            response = requests.get(url, headers=headers, timeout=10)
            soup = BeautifulSoup(response.text, 'html.parser')
            
            results = []
            for li in soup.find_all('li', class_='b_algo')[:num_results]:
                a = li.find('a')
                if a:
                    title = a.text
                    link = a['href']
                    
                    results.append({
                        "title": title,
                        "url": link,
                        "snippet": ""
                    })
            
            return results
            
        except Exception as e:
            logger.error(f"Bing scraping failed: {e}")
            return []
    
    def open_url(self, url: str, **kwargs) -> ActionResult:
        """
        Open a URL in the default browser.
        
        Args:
            url: URL to open
            
        Returns:
            ActionResult
        """
        try:
            # Ensure URL has protocol
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            webbrowser.open(url)
            
            return ActionResult(
                success=True,
                message=f"Opened {url}",
                data={"url": url}
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not open URL: {str(e)}"
            )
    
    def download_file(self, url: str, filename: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Download a file from URL.
        
        Args:
            url: File URL
            filename: Optional filename override
            
        Returns:
            ActionResult
        """
        try:
            # Ensure download directory exists
            self.download_dir.mkdir(parents=True, exist_ok=True)
            
            # Get filename from URL if not provided
            if not filename:
                filename = Path(urllib.parse.urlparse(url).path).name or "download"
            
            download_path = self.download_dir / filename
            
            # Download file
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            
            response = requests.get(url, headers=headers, stream=True, timeout=60)
            response.raise_for_status()
            
            total_size = int(response.headers.get('content-length', 0))
            downloaded = 0
            
            with open(download_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
            
            size_mb = downloaded / (1024 * 1024)
            
            return ActionResult(
                success=True,
                message=f"Downloaded {filename} ({size_mb:.1f} MB)",
                data={
                    "path": str(download_path),
                    "filename": filename,
                    "size_bytes": downloaded,
                    "url": url
                }
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Download failed: {str(e)}"
            )
    
    def get_weather(self, location: Optional[str] = None, **kwargs) -> ActionResult:
        """
        Get weather information for a location.
        
        Args:
            location: City name or location (optional, uses IP geolocation if not provided)
            
        Returns:
            ActionResult with weather data
        """
        try:
            # Use wttr.in for weather data (free, no API key needed)
            if location:
                url = f"https://wttr.in/{quote_plus(location)}?format=j1"
            else:
                url = "https://wttr.in/?format=j1"
            
            response = requests.get(url, timeout=10)
            data = response.json()
            
            current = data['current_condition'][0]
            area = data['nearest_area'][0]
            
            weather_info = {
                "location": f"{area['areaName'][0]['value']}, {area['country'][0]['value']}",
                "temperature_c": current['temp_C'],
                "temperature_f": current['temp_F'],
                "condition": current['weatherDesc'][0]['value'],
                "humidity": current['humidity'],
                "wind": f"{current['windspeedKmph']} km/h",
                "feels_like": current['FeelsLikeC']
            }
            
            return ActionResult(
                success=True,
                message=f"Weather in {weather_info['location']}: {weather_info['condition']}, "
                       f"{weather_info['temperature_c']}°C (feels like {weather_info['feels_like']}°C)",
                data=weather_info
            )
            
        except Exception as e:
            logger.error(f"Weather fetch failed: {e}")
            return ActionResult(
                success=False,
                message=f"Could not get weather: {str(e)}"
            )
    
    def get_news(self, category: str = "general", **kwargs) -> ActionResult:
        """
        Get latest news headlines.
        
        Args:
            category: News category (general, tech, business, etc.)
            
        Returns:
            ActionResult with news headlines
        """
        try:
            # Use RSS feeds for news (no API key needed)
            import feedparser
            
            rss_urls = {
                "general": "http://feeds.bbci.co.uk/news/rss.xml",
                "tech": "http://feeds.bbci.co.uk/news/technology/rss.xml",
                "business": "http://feeds.bbci.co.uk/news/business/rss.xml",
                "science": "http://feeds.bbci.co.uk/news/science_and_environment/rss.xml"
            }
            
            feed_url = rss_urls.get(category.lower(), rss_urls["general"])
            feed = feedparser.parse(feed_url)
            
            headlines = []
            for entry in feed.entries[:10]:
                headlines.append({
                    "title": entry.title,
                    "link": entry.link,
                    "published": entry.get('published', 'Unknown date')
                })
            
            return ActionResult(
                success=True,
                message=f"Latest {category} news: {headlines[0]['title']}" if headlines else "No news found",
                data={
                    "category": category,
                    "headlines": headlines,
                    "source": feed.feed.get('title', 'Unknown')
                }
            )
            
        except ImportError:
            return ActionResult(
                success=False,
                message="News feature requires 'feedparser' package. Install with: pip install feedparser"
            )
        except Exception as e:
            logger.error(f"News fetch failed: {e}")
            return ActionResult(
                success=False,
                message=f"Could not get news: {str(e)}"
            )
    
    def get_page_content(self, url: str, **kwargs) -> ActionResult:
        """
        Fetch and extract content from a web page.
        
        Args:
            url: Page URL
            
        Returns:
            ActionResult with page content
        """
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
            
            response = requests.get(url, headers=headers, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            # Get text content
            text = soup.get_text(separator='\n', strip=True)
            
            # Clean up whitespace
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            text = '\n'.join(lines[:100])  # Limit to first 100 lines
            
            # Get title
            title = soup.find('title')
            title_text = title.text if title else "No title"
            
            return ActionResult(
                success=True,
                message=f"Fetched content from {title_text}",
                data={
                    "url": url,
                    "title": title_text,
                    "content": text,
                    "length": len(text)
                }
            )
            
        except Exception as e:
            return ActionResult(
                success=False,
                message=f"Could not fetch page: {str(e)}"
            )