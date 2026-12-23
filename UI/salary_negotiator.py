import os
from flask import Blueprint, request, jsonify
import openai

salary_bp = Blueprint('salary_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@salary_bp.route('/salary-negotiate', methods=['POST'])
def salary_negotiate():
    data = request.get_json()
    if not data or 'offer' not in data or 'target' not in data:
        return jsonify({'error': 'Offer and target required'}), 400
    
    offer = data['offer']
    target = data['target']
    
    prompt = 'Current Offer: ' + offer + '\n\nTarget Compensation: ' + target
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert salary negotiation coach providing strategic counter-offer advice."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=500
    )
    
    strategy = response.choices[0].message.content.strip()
    return jsonify({'strategy': strategy}), 200
