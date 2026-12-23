import os
from flask import Blueprint, request, jsonify
import pdfplumber
import openai

resume_bp = Blueprint('resume_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@resume_bp.route('/analyze-resume', methods=['POST'])
def analyze_resume():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
    
    extracted_text = ""
    with pdfplumber.open(file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                extracted_text += text + "\n"
                
    prompt = f"Analyze the following resume and provide strengths, weaknesses, and tips for improvement:\n\n{extracted_text}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert career coach and resume reviewer."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=500
    )
    
    analysis = response.choices[0].message.content.strip()
    return jsonify({'analysis': analysis}), 200
