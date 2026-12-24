import os
from flask import Blueprint, request, jsonify
import openai

interview_scheduling_bp = Blueprint('interview_scheduling_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@interview_scheduling_bp.route('/schedule-interview', methods=['POST'])
def schedule_interview():
    data = request.get_json()
    if not data or 'role' not in data or 'availability' not in data:
        return jsonify({'error': 'Role and availability required'}), 400
    
    role = data['role']
    availability = data['availability']
    
    prompt = f"Draft a professional interview scheduling and coordination email for the role of {role} based on this candidate availability: {availability}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are a professional corporate recruiter coordinating interview schedules with candidates."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    email_draft = response.choices[0].message.content.strip()
    return jsonify({'email_draft': email_draft}), 200