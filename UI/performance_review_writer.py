import os
from flask import Blueprint, request, jsonify
import openai

performance_review_bp = Blueprint('performance_review_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@performance_review_bp.route('/generate-performance-review', methods=['POST'])
def generate_performance_review():
    data = request.get_json()
    if not data or 'achievements' not in data or 'role' not in data:
        return jsonify({'error': 'Role and achievements required'}), 400
    
    role = data['role']
    achievements = data['achievements']
    
    prompt = 'Write a professional self-performance review for the role of ' + role + ' based on these key achievements and contributions:\n\n' + achievements
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career coach helping professionals write impactful, metrics-driven self-performance reviews."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=600
    )
    
    review = response.choices[0].message.content.strip()
    return jsonify({'performance_review': review}), 200