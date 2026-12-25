import os
from flask import Blueprint, request, jsonify
import openai

goal_setting_bp = Blueprint('goal_setting_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@goal_setting_bp.route('/goal-setting-advice', methods=['POST'])
def goal_setting_advice():
    data = request.get_json()
    if not data or 'objective' not in data:
        return jsonify({'error': 'Objective required'}), 400
    
    objective = data['objective']
    prompt = f"Help break down this professional objective into SMART goals and actionable milestones:\n\n{objective}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a professional goal-setting coach specializing in strategic planning and career milestones."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'goal_advice': advice}), 200