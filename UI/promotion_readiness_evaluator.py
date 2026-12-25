import os
from flask import Blueprint, request, jsonify
import openai

promotion_readiness_bp = Blueprint('promotion_readiness_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@promotion_readiness_bp.route('/evaluate-promotion', methods=['POST'])
def evaluate_promotion():
    data = request.get_json()
    if not data or 'current_role' not in data or 'target_role' not in data or 'accomplishments' not in data:
        return jsonify({'error': 'Current role, target role, and accomplishments required'}), 400
    
    current_role = data['current_role']
    target_role = data['target_role']
    accomplishments = data['accomplishments']
    
    prompt = 'Evaluate promotion readiness from ' + current_role + ' to ' + target_role + ' based on these accomplishments:\n\n' + accomplishments
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career advancement coach and executive mentor evaluating readiness for career promotion."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=600
    )
    
    evaluation = response.choices[0].message.content.strip()
    return jsonify({'promotion_evaluation': evaluation}), 200