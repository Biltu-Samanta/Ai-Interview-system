import os
from flask import Blueprint, request, jsonify
import openai

burnout_prevention_bp = Blueprint('burnout_prevention_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@burnout_prevention_bp.route('/burnout-advice', methods=['POST'])
def burnout_advice():
    data = request.get_json()
    if not data or 'workload_description' not in data:
        return jsonify({'error': 'Workload description required'}), 400
    
    workload = data['workload_description']
    prompt = f"Provide practical burnout prevention strategies and actionable work-life balance advice for this professional situation:\n\n{workload}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an empathetic workplace wellness coach specializing in burnout prevention and stress management."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'burnout_advice': advice}), 200