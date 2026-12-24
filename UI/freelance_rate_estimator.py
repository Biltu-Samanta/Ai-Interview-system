import os
from flask import Blueprint, request, jsonify
import openai

freelance_rate_bp = Blueprint('freelance_rate_bp', __name__)
openai.api_key = os.getenv('OPENAI_API_KEY')

@freelance_rate_bp.route('/estimate-freelance-rate', methods=['POST'])
def estimate_rate():
    data = request.get_json()
    if not data or 'desired_annual_income' not in data or 'expenses' not in data or 'billable_hours_per_week' not in data:
        return jsonify({'error': 'Desired annual income, expenses, and billable hours required'}), 400
    
    income = data['desired_annual_income']
    expenses = data['expenses']
    hours = data['billable_hours_per_week']
    
    prompt = f"Calculate a recommended hourly and project freelance rate based on these financial targets:\nDesired Annual Income: {income}\nAnnual Business Expenses: {expenses}\nBillable Hours Per Week: {hours}"
    
    response = openai.ChatCompletion.create(
        model="gpt-3.5-turbo",
        messages=[
            {"role": "system", "content": "You are an expert freelance business consultant helping professionals calculate sustainable and profitable pricing models."},
            {"role": "user", "content": prompt}
        ],
        max_tokens=400
    )
    
    rate_advice = response.choices[0].message.content.strip()
    return jsonify({'rate_estimate': rate_advice}), 200