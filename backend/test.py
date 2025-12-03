import requests

MAX_SEARCH_RESULTS = 5  # Maximum number of web search results to return  
DUCKDUCKGO_API_URL = "https://api.duckduckgo.com"

def search_web_for_relevant_sources(query):
    try:
        response = requests.get(DUCKDUCKGO_API_URL, params={"q": query, "format": "json"})
        response.raise_for_status()
        results = response.json()
        
        print("API Raw Response:", results)  # Debugging line
        
        if "RelatedTopics" in results:
            web_results = [
                {"title": item["Text"], "url": item["FirstURL"]}
                for item in results["RelatedTopics"] if "FirstURL" in item
            ]
            print("Extracted Web Results:", web_results)  # Debugging line
            return web_results
        
        print("No RelatedTopics Found")  # Debugging line
        return []
    except Exception as e:
        print(f"Error fetching search results: {e}")
        return []
    
web_sources = search_web_for_relevant_sources("Python Programming")
print(len(web_sources))
print(web_sources)