"""
Simple Flask API that ONLY uses Gemini - no Ollama fallback
"""
from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import sys
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))

import google.generativeai as genai
from xiaozhi_lookup_backend import search_datahoc, analyze_lookup_query

app = Flask(__name__)
CORS(app)

# Configure Gemini
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

print(f"🔑 Gemini API Key: {GEMINI_API_KEY[:20]}..." if GEMINI_API_KEY else "❌ No API key")
genai.configure(api_key=GEMINI_API_KEY)

@app.route('/api/test-search', methods=['POST'])
def test_search():
    """Test endpoint using only Gemini"""
    data = request.get_json()
    query = data.get('query', '')
    
    print(f"\n🔍 Query: {query}")
    
    # Search
    analysis = analyze_lookup_query(query, "test@user.com")
    matches = search_datahoc(query, exhaustive_mode=False, analysis=analysis)
    
    print(f"📊 Found {len(matches)} matches")
    
    if not matches:
        return jsonify({
            'query': query,
            'message': 'Không tìm thấy kết quả',
            'matches': []
        })
    
    # Build context
    context_parts = []
    for match in matches[:3]:
        content = match.get('content', '')
        title = match.get('title', '')
        if content:
            context_parts.append(f"## {title}\n{content}")
    
    context = "\n\n".join(context_parts)
    print(f"📝 Context: {len(context)} chars")
    
    # Call Gemini
    print("🚀 Calling Gemini API...")
    try:
        model = genai.GenerativeModel(GEMINI_MODEL)
        prompt = f"""Bạn là trợ lý AI tiếng Việt. Dựa vào ngữ cảnh dưới đây, hãy trả lời câu hỏi một cách đầy đủ và rõ ràng.

Ngữ cảnh:
{context}

Câu hỏi: {query}

Hãy trả lời hoàn toàn bằng tiếng Việt."""

        response = model.generate_content(prompt)
        answer = response.text
        
        print(f"✅ Gemini response: {len(answer)} chars")
        print(f"Answer: {answer[:100]}...")
        
        return jsonify({
            'query': query,
            'message': answer,
            'matches': matches
        })
        
    except Exception as e:
        print(f"❌ Gemini error: {e}")
        return jsonify({
            'query': query,
            'message': f'Lỗi Gemini: {str(e)}',
            'matches': matches
        }), 500

if __name__ == '__main__':
    print("🚀 Simple Gemini API Server")
    print(f"📡 Using model: {GEMINI_MODEL}")
    app.run(port=5001, debug=False)
