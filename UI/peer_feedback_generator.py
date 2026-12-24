import os
from flask import Blueprint, request, jsonify
import openai

peer_feedback_bp = Blueprint('peer_feedback_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@peer_feedback_bp.route('/generate-peer-feedback', methods=['POST'])
def generate_peer_feedback():
    data = request.get_json()
    if not data or 'performance_notes' not in data:
        return jsonify({'error': 'Performance notes required'}), 400
    
    notes = data['performance_notes']
    prompt = "Write constructive peer feedback based on these performance notes:\n\n" + notes
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert manager helping write professional and constructive peer feedback."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    feedback = response.choices[0].message.content.strip()
    return jsonify({'peer_feedback': feedback}), 200