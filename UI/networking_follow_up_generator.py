import os
from flask import Blueprint, request, jsonify
import openai

networking_follow_up_bp = Blueprint('networking_follow_up_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@networking_follow_up_bp.route('/generate-follow-up', methods=['POST'])
def generate_follow_up():
    data = request.get_json()
    if not data or 'context' not in data:
        return jsonify({'error': 'Context is required'}), 400
    
    context = data['context']
    prompt = f"Write a professional, warm, and engaging networking follow-up message based on this context:\n\n{context}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert networking coach crafting polished, professional follow-up messages."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    follow_up = response.choices[0].message.content.strip()
    return jsonify({'follow_up_message': follow_up}), 200