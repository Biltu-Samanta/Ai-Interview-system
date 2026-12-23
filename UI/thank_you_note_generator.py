import os
from flask import Blueprint, request, jsonify
import openai

thank_you_bp = Blueprint('thank_you_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@thank_you_bp.route('/generate-thank-you', methods=['POST'])
def generate_thank_you():
    data = request.get_json()
    if not data or 'interviewer_name' not in data or 'role' not in data:
        return jsonify({'error': 'Interviewer name and role required'}), 400
    
    name = data['interviewer_name']
    role = data['role']
    details = data.get('details', '')
    
    prompt = f'Write a professional post-interview thank you note for {{name}} regarding the {{role}} position. Additional context: {{details}}'
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career advisor crafting polite and effective post-interview thank you notes."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=300
    )
    
    note = response.choices[0].message.content.strip()
    return jsonify({'thank_you_note': note}), 200