import os
from flask import Blueprint, request, jsonify
import openai

linkedin_bp = Blueprint('linkedin_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@linkedin_bp.route('/optimize-linkedin', methods=['POST'])
def optimize_linkedin():
    data = request.get_json()
    if not data or 'profile' not in data:
        return jsonify({'error': 'Profile summary required'}), 400
    
    profile = data['profile']
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert LinkedIn profile optimization consultant. Provide actionable advice to improve headline, summary, and experience sections for recruiters."},
            {"role": "user", "content": profile}
        ],
        max_tokens=500
    )
    
    optimization = response.choices[0].message.content.strip()
    return jsonify({'optimization': optimization}), 200