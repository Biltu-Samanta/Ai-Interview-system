import os
from flask import Blueprint, request, jsonify
import openai

interview_bp = Blueprint('interview_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@interview_bp.route('/mock-interview', methods=['POST'])
def mock_interview():
    data = request.get_json()
    if not data or 'role' not in data or 'answer' not in data:
        return jsonify({'error': 'Role and answer required'}), 400
    
    role = data['role']
    answer = data['answer']
    
    prompt = 'Role: ' + role + '\n\nCandidate Answer: ' + answer
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a strict technical interviewer evaluating candidate answers."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    feedback = response.choices[0].message.content.strip()
    return jsonify({'feedback': feedback}), 200