import os
from flask import Blueprint, request, jsonify
import openai

productivity_bp = Blueprint('productivity_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@productivity_bp.route('/productivity-advice', methods=['POST'])
def productivity_advice():
    data = request.get_json()
    if not data or 'daily_habits' not in data:
        return jsonify({'error': 'Daily habits description required'}), 400
    
    habits = data['daily_habits']
    prompt = f"Provide practical productivity tips and time management strategies based on these daily habits:\n\n{habits}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert productivity coach helping professionals optimize their time and focus."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'productivity_advice': advice}), 200
