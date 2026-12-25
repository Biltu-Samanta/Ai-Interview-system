import os
from flask import Blueprint, request, jsonify
import openai

reference_check_bp = Blueprint('reference_check_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@reference_check_bp.route('/prepare-reference', methods=['POST'])
def prepare_reference():
    data = request.get_json()
    if not data or 'role_description' not in data:
        return jsonify({'error': 'Role description required'}), 400
    
    role = data['role_description']
    prompt = f"Generate comprehensive guidance and talking points for professional references supporting a candidate applying for this role:\n\n{role}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert executive recruiter helping professional references prepare impactful endorsements."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    guidance = response.choices[0].message.content.strip()
    return jsonify({'reference_guidance': guidance}), 200