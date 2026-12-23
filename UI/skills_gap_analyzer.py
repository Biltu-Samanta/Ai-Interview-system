import os
from flask import Blueprint, request, jsonify
import openai

skills_gap_bp = Blueprint('skills_gap_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@skills_gap_bp.route('/analyze-skills-gap', methods=['POST'])
def analyze_skills_gap():
    data = request.get_json()
    if not data or 'current_skills' not in data or 'target_role' not in data:
        return jsonify({'error': 'Current skills and target role required'}), 400
    
    current_skills = data['current_skills']
    target_role = data['target_role']
    
    prompt = f"Current Skills:\n{current_skills}\n\nTarget Role:\n{target_role}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career mentor analyzing skill gaps and providing a roadmap to acquire missing skills for a target role."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=500
    )
    
    analysis = response.choices[0].message.content.strip()
    return jsonify({'skills_gap_analysis': analysis}), 200
