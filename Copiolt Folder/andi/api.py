# API integration for Andi
import requests
class APIClient:
    def get(self, url):
        response = requests.get(url)
        return response.json()
