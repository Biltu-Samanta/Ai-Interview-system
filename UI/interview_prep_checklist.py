import os
from flask import Blueprint, request, jsonify
import openai

interview_prep_bp = Blueprint('interview_prep_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@interview_prep_bp.route('/interview-prep', methods=['POST'])
def interview_prep():
    data = request.get_json()
    if not data or 'role' not in data:
        return jsonify({'error': 'Role required'}), 400
    
    role = data['role']
    prompt = f"Create a comprehensive interview preparation checklist for this role:\n\n{role}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert interview coach creating practical and actionable preparation checklists for job seekers."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    checklist = response.choices[0].message.content.strip()
    return jsonify({'checklist': checklist}), 200