from flask import Flask, request, jsonify
from flask_cors import CORS
from transformers import pipeline
import pdfplumber
import os
import pytesseract
from PIL import Image
import io
import google.generativeai as genai
from typing import Optional, List, Dict, Any
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
import time
import re

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "AIzaSyDX1b7E47JoEVoIh8JSQU0n24BGn3-IIMI")
genai.configure(api_key=GEMINI_API_KEY)

MAX_TEXT_LENGTH = 1024  
MAX_SUMMARY_LENGTH = 500  
MIN_SUMMARY_LENGTH = 100  
ALLOWED_EXTENSIONS = {'pdf', 'txt', 'png', 'jpg', 'jpeg'}  
TEMP_DIR = "temp"  
MAX_WEB_RESULTS = 3  

app = Flask(__name__)
CORS(app)

summarizer = pipeline("summarization", model="facebook/bart-large-cnn")
qa_model = pipeline("question-answering", model="deepset/roberta-base-squad2")

SAMPLE_QA = [
    {"question": "What is this application?", 
     "answer": "This is a document analysis tool that summarizes content and answers questions about your documents."},
    {"question": "What file types can I upload?", 
     "answer": "You can upload PDF, TXT, PNG, JPG, and JPEG files for processing."},
    {"question": "How does the question answering work?", 
     "answer": "The application uses Google Gemini AI to find answers within your document content and relevant web sources."}
]

def is_valid_file_extension(filename: str) -> bool:
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_file(file_path: str, file_extension: str) -> Optional[str]:
    try:
        if file_extension == 'pdf':
            with pdfplumber.open(file_path) as pdf_document:
                return " ".join(page.extract_text() or "" for page in pdf_document.pages).strip()
        elif file_extension in ['png', 'jpg', 'jpeg']:
            image = Image.open(file_path)
            return pytesseract.image_to_string(image) or "No text could be extracted from this image."
        else:  
            with open(file_path, 'r', encoding='utf-8', errors='replace') as text_file:
                return text_file.read().strip()
    except Exception as error:
        raise ValueError(f"Error extracting text: {str(error)}")

def web_search(query: str, num_results: int = MAX_WEB_RESULTS) -> List[Dict]:
    """Perform web search and return relevant results"""
    results = []
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    try:
        search_url = f"https://www.google.com/search?q={quote_plus(query)}"
        response = requests.get(search_url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            search_results = soup.find_all('div', class_='g')
            
            for i, result in enumerate(search_results):
                if i >= num_results:
                    break
                    
                title_element = result.find('h3')
                link_element = result.find('a')
                snippet_element = result.find('div', class_='VwiC3b')
                
                title = title_element.text if title_element else "No title found"
                link = link_element['href'] if link_element and link_element.has_attr('href') else "#"
                snippet = snippet_element.text if snippet_element else "No description available"
                
                if link.startswith('/url?q='):
                    link = link.split('/url?q=')[1].split('&')[0]
                
                results.append({
                    "title": title,
                    "link": link,
                    "snippet": snippet
                })
                
                try:
                    content_response = requests.get(link, headers=headers, timeout=5)
                    if content_response.status_code == 200:
                        content_soup = BeautifulSoup(content_response.text, 'html.parser')
                        paragraphs = content_soup.find_all('p')
                        content = ' '.join([p.text for p in paragraphs[:10]])  
                        results[-1]["content"] = content[:5000]  
                except Exception as e:
                    results[-1]["content"] = snippet  
        else:
            print(f"Search request failed with status code: {response.status_code}")
            
    except Exception as e:
        print(f"Error during web search: {e}")
    
    return results

def answer_with_gemini(question: str, context: str, web_data: List[Dict] = None) -> Dict[str, Any]:
    try:
        model = genai.GenerativeModel("gemini-pro")
        
        web_context = ""
        if web_data and len(web_data) > 0:
            web_context = "RELEVANT WEB SOURCES:\n"
            for i, source in enumerate(web_data):
                title = source.get("title", "Untitled Source")
                content = source.get("content", source.get("snippet", "No content available"))
                web_context += f"Source {i+1}: {title}\n{content[:1000]}\n\n"  # Limit each source
        
        prompt = f"""
        Answer the following question based on the provided document content and relevant web information.
        
        DOCUMENT CONTENT:
        {context[:5000]}  # Limit context to avoid token limits
        
        {web_context}
        
        QUESTION: {question}
        
        Please provide a comprehensive answer with high confidence. If the document content doesn't contain the answer, indicate that and use the web sources if available.
        """
        
        generation_config = {
            "temperature": 0.2, 
            "top_p": 0.8,
            "top_k": 40,
            "max_output_tokens": 1024,
        }
        
        safety_settings = [
            {
                "category": "HARM_CATEGORY_HARASSMENT",
                "threshold": "BLOCK_MEDIUM_AND_ABOVE"
            },
            {
                "category": "HARM_CATEGORY_HATE_SPEECH",
                "threshold": "BLOCK_MEDIUM_AND_ABOVE"
            },
            {
                "category": "HARM_CATEGORY_SEXUALLY_EXPLICIT",
                "threshold": "BLOCK_MEDIUM_AND_ABOVE"
            },
            {
                "category": "HARM_CATEGORY_DANGEROUS_CONTENT",
                "threshold": "BLOCK_MEDIUM_AND_ABOVE"
            },
        ]
        
        response = model.generate_content(
            prompt,
            generation_config=generation_config,
            safety_settings=safety_settings
        )
        
        if response and hasattr(response, 'text'):
            return {
                "answer": response.text,
                "model": "gemini-pro",
                "confidence": 90,  
                "has_web_data": bool(web_data and len(web_data) > 0)
            }
        else:
            print("Gemini response missing text attribute, falling back to QA model")
            return answer_with_qa_model(question, context)
            
    except Exception as error:
        print(f"Gemini error: {error}")
        return answer_with_qa_model(question, context)

def answer_with_qa_model(question: str, context: str) -> Dict[str, Any]:
    try:
        if len(context) > 1000:
            truncated_context = context[:1000]
        else:
            truncated_context = context
            
        result = qa_model(question=question, context=truncated_context)
        
        return {
            "answer": result["answer"],
            "confidence": round(result["score"] * 100, 2), 
            "model": "roberta-base-squad2",
            "has_web_data": False
        }
    except Exception as error:
        return {
            "answer": "Unable to answer this question based on the document content.",
            "confidence": 0,
            "error": str(error),
            "model": "error",
            "has_web_data": False
        }

@app.route('/summarize', methods=['POST'])
def summarize_document():
    try:
        if 'files[]' in request.files:
            files = request.files.getlist('files[]')
            if not files or len(files) == 0:
                return jsonify({"error": "No files uploaded"}), 400
                
            combined_text = ""
            file_names = []
            
            for uploaded_file in files:
                if not uploaded_file or not uploaded_file.filename:
                    continue
                    
                if not is_valid_file_extension(uploaded_file.filename):
                    continue
                    
                os.makedirs(TEMP_DIR, exist_ok=True)
                temporary_file_path = os.path.join(TEMP_DIR, uploaded_file.filename)
                
                try:
                    uploaded_file.save(temporary_file_path)
                    file_extension = uploaded_file.filename.rsplit('.', 1)[1].lower()
                    extracted_text = extract_text_from_file(temporary_file_path, file_extension)
                    
                    if extracted_text:
                        combined_text += extracted_text + "\n\n"
                        file_names.append(uploaded_file.filename)
                finally:
                    if os.path.exists(temporary_file_path):
                        os.remove(temporary_file_path)
            
            if not combined_text:
                return jsonify({"error": "No text could be extracted from the files"}), 400
                
            full_document_text = combined_text
            if len(combined_text) > MAX_TEXT_LENGTH:
                combined_text = combined_text[:MAX_TEXT_LENGTH]
                
            generated_summary = summarizer(
                combined_text,
                max_length=MAX_SUMMARY_LENGTH,
                min_length=MIN_SUMMARY_LENGTH,
                do_sample=False
            )[0]['summary_text']
            
            try:
                model = genai.GenerativeModel("gemini-pro")
                topic_prompt = f"""
                Extract 3-5 key topics or search keywords from this text, formatted as a comma-separated list.
                Text: {combined_text[:3000]}
                """
                topic_response = model.generate_content(topic_prompt)
                search_keywords = topic_response.text if hasattr(topic_response, 'text') else ""
                
                search_keywords = re.sub(r'^\d+\.\s*', '', search_keywords, flags=re.MULTILINE)
                search_keywords = search_keywords.replace('\n', ', ')
            except Exception as e:
                print(f"Error generating keywords: {e}")
                search_keywords = ""
            
            return jsonify({
                "summary": generated_summary,
                "original_length": len(full_document_text),
                "summary_length": len(generated_summary),
                "document_text": full_document_text,
                "processed_files": file_names,
                "sample_qa": SAMPLE_QA,
                "search_keywords": search_keywords
            })
            
        elif 'file' in request.files:
            uploaded_file = request.files['file']
            if not uploaded_file or not uploaded_file.filename:
                return jsonify({"error": "Invalid file"}), 400

            if not is_valid_file_extension(uploaded_file.filename):
                return jsonify({"error": f"Unsupported file type. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"}), 400

            os.makedirs(TEMP_DIR, exist_ok=True)
            temporary_file_path = os.path.join(TEMP_DIR, uploaded_file.filename)

            try:
                uploaded_file.save(temporary_file_path)
                file_extension = uploaded_file.filename.rsplit('.', 1)[1].lower()
                extracted_text = extract_text_from_file(temporary_file_path, file_extension)

                if not extracted_text:
                    return jsonify({"error": "No text could be extracted from the file"}), 400

                full_document_text = extracted_text
                
                if len(extracted_text) > MAX_TEXT_LENGTH:
                    extracted_text = extracted_text[:MAX_TEXT_LENGTH]

                generated_summary = summarizer(
                    extracted_text,
                    max_length=MAX_SUMMARY_LENGTH,
                    min_length=MIN_SUMMARY_LENGTH,
                    do_sample=False
                )[0]['summary_text']
                
                try:
                    model = genai.GenerativeModel("gemini-pro")
                    topic_prompt = f"""
                    Extract 3-5 key topics or search keywords from this text, formatted as a comma-separated list.
                    Text: {extracted_text[:3000]}
                    """
                    topic_response = model.generate_content(topic_prompt)
                    search_keywords = topic_response.text if hasattr(topic_response, 'text') else ""
                    
                    search_keywords = re.sub(r'^\d+\.\s*', '', search_keywords, flags=re.MULTILINE)
                    search_keywords = search_keywords.replace('\n', ', ')
                except Exception as e:
                    print(f"Error generating keywords: {e}")
                    search_keywords = ""

                return jsonify({
                    "summary": generated_summary,
                    "original_length": len(full_document_text),
                    "summary_length": len(generated_summary),
                    "document_text": full_document_text,
                    "sample_qa": SAMPLE_QA,
                    "search_keywords": search_keywords
                })

            finally:
                if os.path.exists(temporary_file_path):
                    os.remove(temporary_file_path)
        else:
            return jsonify({"error": "No file uploaded"}), 400

    except Exception as error:
        return jsonify({
            "error": "An error occurred while processing the file",
            "details": str(error)
        }), 500

@app.route('/ask', methods=['POST'])
def ask_question():
    try:
        request_data = request.json
        
        if not request_data or 'question' not in request_data or 'document_text' not in request_data:
            return jsonify({"error": "Missing required fields: question and document_text"}), 400
            
        question = request_data.get('question')
        document_text = request_data.get('document_text')
        use_web = request_data.get('use_web', True)  
        
        if not question or not document_text:
            return jsonify({"error": "Question or document text cannot be empty"}), 400
        
        web_data = None
        if use_web:
            try:
                search_query = f"{question} {' '.join(document_text.split()[:20])}"  # Use question + first 20 words
                web_data = web_search(search_query)
            except Exception as web_error:
                print(f"Web search error: {web_error}")
            
        answer_data = answer_with_gemini(question, document_text, web_data)
        
        if web_data:
            answer_data["web_sources"] = [{
                "title": item.get("title"),
                "link": item.get("link"),
                "snippet": item.get("snippet")
            } for item in web_data]
        
        return jsonify(answer_data)
        
    except Exception as error:
        return jsonify({
            "error": "An error occurred while processing the question",
            "details": str(error)
        }), 500

@app.route('/web_search', methods=['POST'])
def perform_web_search():
    try:
        request_data = request.json
        query = request_data.get('query')
        
        if not query:
            return jsonify({"error": "Query is required"}), 400
            
        results = web_search(query)
        return jsonify({"results": results})
        
    except Exception as error:
        return jsonify({
            "error": "Error performing web search",
            "details": str(error)
        }), 500

@app.route('/sample_qa', methods=['GET'])
def get_sample_qa():
    return jsonify(SAMPLE_QA)

if __name__ == '__main__':
    app.run(debug=True)