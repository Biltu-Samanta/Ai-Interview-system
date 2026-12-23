import os
from flask import Blueprint, request, jsonify
import openai

job_match_bp = Blueprint('job_match_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@job_match_bp.route('/analyze-match', methods=['POST'])
def analyze_match():
    data = request.get_json()
    if not data or 'resume' not in data or 'job_description' not in data:
        return jsonify({'error': 'Resume and job description required'}), 400
    
    resume = data['resume']
    job_desc = data['job_description']
    
    prompt = 'Resume:\n' + resume + '\n\nJob Description:\n' + job_desc
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert recruiter analyzing how well a resume matches a job description. Provide a match percentage and actionable feedback."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=500
    )
    
    analysis = response.choices[0].message.content.strip()
    return jsonify({'analysis': analysis}), 200
