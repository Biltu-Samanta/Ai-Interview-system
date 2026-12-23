import os
from flask import Blueprint, request, jsonify
import openai

reference_request_bp = Blueprint('reference_request_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@reference_request_bp.route('/generate-reference-request', methods=['POST'])
def generate_reference_request():
    data = request.get_json()
    if not data or 'manager_name' not in data or 'context' not in data:
        return jsonify({'error': 'Manager name and context required'}), 400
    
    manager_name = data['manager_name']
    context = data['context']
    
    prompt = f"Write a professional reference request email to {manager_name} based on this context:\n\n{context}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career communicator crafting polite and effective professional reference request emails."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    reference_request = response.choices[0].message.content.strip()
    return jsonify({'reference_request': reference_request}), 200
