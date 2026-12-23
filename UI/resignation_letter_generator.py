import os
from flask import Blueprint, request, jsonify
import openai

resignation_bp = Blueprint('resignation_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@resignation_bp.route('/generate-resignation', methods=['POST'])
def generate_resignation():
    data = request.get_json()
    if not data or 'reason' not in data or 'last_day' not in data:
        return jsonify({'error': 'Reason and last day required'}), 400
    
    reason = data['reason']
    last_day = data['last_day']
    tone = data.get('tone', 'professional')
    
    prompt = f'Write a {tone} resignation letter. Reason for leaving: {reason}. Last day of employment: {last_day}.'
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career advisor helping users write polite, clear, and professional resignation letters."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    resignation_letter = response.choices[0].message.content.strip()
    return jsonify({'resignation_letter': resignation_letter}), 200
