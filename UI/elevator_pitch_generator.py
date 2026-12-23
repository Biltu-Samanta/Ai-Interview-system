import os
from flask import Blueprint, request, jsonify
import openai

elevator_pitch_bp = Blueprint('elevator_pitch_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@elevator_pitch_bp.route('/generate-elevator-pitch', methods=['POST'])
def generate_elevator_pitch():
    data = request.get_json()
    if not data or 'background' not in data:
        return jsonify({'error': 'Background required'}), 400
    
    background = data['background']
    prompt = f"Create a compelling 30-second professional elevator pitch based on this background:\n\n{background}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career branding coach crafting concise, engaging, and professional elevator pitches."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=300
    )
    
    pitch = response.choices[0].message.content.strip()
    return jsonify({'elevator_pitch': pitch}), 200