import os
from flask import Blueprint, request, jsonify
import openai

career_bp = Blueprint('career_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@career_bp.route('/career-advice', methods=['POST'])
def career_advice():
    data = request.get_json()
    if not data or 'query' not in data:
        return jsonify({'error': 'No query provided'}), 400
    
    query = data['query']
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career advisor helping users navigate career choices and growth."},
            {"role": "user", "content": query}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'advice': advice}), 200