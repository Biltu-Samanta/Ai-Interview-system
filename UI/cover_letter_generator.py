import os
from flask import Blueprint, request, jsonify
import openai

cover_letter_bp = Blueprint('cover_letter_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@cover_letter_bp.route('/generate-cover-letter', methods=['POST'])
def generate_cover_letter():
    data = request.get_json()
    if not data or 'job_description' not in data or 'experience' not in data:
        return jsonify({'error': 'Job description and experience required'}), 400
    
    job_desc = data['job_description']
    experience = data['experience']
    
    prompt = f"Write a professional cover letter based on this experience:\n\n{experience}\n\nFor this job description:\n\n{job_desc}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career writer crafting compelling and tailored cover letters."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=600
    )
    
    cover_letter = response.choices[0].message.content.strip()
    return jsonify({'cover_letter': cover_letter}), 200
