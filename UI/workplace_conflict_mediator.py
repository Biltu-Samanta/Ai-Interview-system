import os
from flask import Blueprint, request, jsonify
import openai

workplace_conflict_bp = Blueprint('workplace_conflict_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@workplace_conflict_bp.route('/mediate-conflict', methods=['POST'])
def mediate_conflict():
    data = request.get_json()
    if not data or 'conflict_description' not in data:
        return jsonify({'error': 'Conflict description required'}), 400
    
    conflict = data['conflict_description']
    prompt = 'Provide professional mediation steps, communication strategies, and de-escalation tactics for this workplace conflict:\n\n' + conflict
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert HR mediator specializing in workplace conflict resolution and collaborative communication."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=450
    )
    
    mediation_advice = response.choices[0].message.content.strip()
    return jsonify({'mediation_advice': mediation_advice}), 200