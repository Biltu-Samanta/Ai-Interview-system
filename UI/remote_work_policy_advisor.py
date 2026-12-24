import os
from flask import Blueprint, request, jsonify
import openai

remote_work_policy_bp = Blueprint('remote_work_policy_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@remote_work_policy_bp.route('/remote-policy-advice', methods=['POST'])
def remote_policy_advice():
    data = request.get_json()
    if not data or 'policy_question' not in data:
        return jsonify({'error': 'Policy question required'}), 400
    
    question = data['policy_question']
    prompt = f"Provide expert guidance and best practices regarding this remote work policy or asynchronous management situation:\n\n{question}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an experienced remote work consultant specializing in distributed team operations, asynchronous workflows, and remote company policies."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    advice = response.choices[0].message.content.strip()
    return jsonify({'policy_advice': advice}), 200
