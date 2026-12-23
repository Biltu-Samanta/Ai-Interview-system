import os
from flask import Blueprint, request, jsonify
import openai

networking_icebreaker_bp = Blueprint('networking_icebreaker_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@networking_icebreaker_bp.route('/generate-icebreaker', methods=['POST'])
def generate_icebreaker():
    data = request.get_json()
    if not data or 'target_audience' not in data:
        return jsonify({'error': 'Target audience required'}), 400
    
    target_audience = data['target_audience']
    context = data.get('context', 'general professional networking event')
    
    prompt = f"Create 3 professional and engaging networking icebreaker messages tailored for: {target_audience}. Context: {context}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert networking coach crafting icebreakers that build authentic professional connections."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=350
    )
    
    icebreakers = response.choices[0].message.content.strip()
    return jsonify({'icebreakers': icebreakers}), 200