from flask import Flask, request, jsonify
from flask_cors import CORS
import firebase_admin
from firebase_admin import credentials, firestore
from collections import defaultdict
import os, json, time

# 🔷 FIREBASE ENV
firebase_json = os.environ.get("FIREBASE_KEY")
cred_dict = json.loads(firebase_json)
cred = credentials.Certificate(cred_dict)

firebase_admin.initialize_app(cred)
db = firestore.client()

# 🔷 LOAD DATA
def load_dataset():
    docs = db.collection("draw_results").stream()
    dataset = []

    for doc in docs:
        data = doc.to_dict()
        numbers = data.get("numbers", [])

        for idx, num in enumerate(numbers):
            try:
                num = int(num)
            except:
                continue

            position = 1 if idx == 0 else 2 if idx <= 3 else 3
            dataset.append({"number": num, "position": position})

    return dataset

# 🔷 BUILD MODEL
def build_model():
    global DATASET, number_stats, TOTAL_ENTRIES

    DATASET = load_dataset()
    number_stats = defaultdict(list)

    for i, item in enumerate(DATASET):
        number_stats[item["number"]].append({
            "index": i,
            "position": item["position"]
        })

    TOTAL_ENTRIES = len(DATASET)

build_model()

# 🔷 PROBABILITY
def calculate_probability(bond_number):
    occurrences = number_stats.get(bond_number, [])
    win_count = len(occurrences)

    freq = 1/(win_count+1) if win_count else 1
    recency = ((TOTAL_ENTRIES - occurrences[-1]["index"]) / TOTAL_ENTRIES) if win_count else 1

    pos_score = sum([1 if o["position"]==1 else 0.6 if o["position"]==2 else 0.2 for o in occurrences])
    pos_score = pos_score / win_count if win_count else 0.5

    score = round((0.4*freq)+(0.4*recency)+(0.2*pos_score)*100,2)

    if score >= 75:
        status = "High"
    elif score >= 50:
        status = "Medium"
    elif score >= 25:
        status = "Low"
    else:
        status = "Very Low"

    return score, status

# 🔷 FUNCTIONS
def add_bond(user_id, bond_id):
    num = int(bond_id.replace("B-",""))
    prob, status = calculate_probability(num)

    db.collection("artifacts").document("default-app-id")\
    .collection("users").document(user_id)\
    .collection("bonds").document(bond_id).set({
        "probability": prob,
        "status": status
    })

    return {"probability": prob, "status": status}

def recommend(budget):
    if budget <= 1000:
        return {"denomination":"Rs-100","quantity":budget//100}
    elif budget <= 5000:
        return {"denomination":"Rs-750","quantity":budget//750}
    else:
        return {"denomination":"Rs-1500","quantity":budget//1500}

# 🔷 FLASK
app = Flask(__name__)
CORS(app)

@app.route('/')
def home():
    return "API Running"

@app.route('/getProbability', methods=['POST'])
def prob():
    data = request.get_json(force=True)
    num = int(data["bondId"].replace("B-",""))
    p,s = calculate_probability(num)
    return jsonify({"probability":p,"status":s})

@app.route('/addBond', methods=['POST'])
def add():
    data = request.get_json(force=True)
    return jsonify(add_bond(data["userId"], data["bondId"]))

@app.route('/recommend', methods=['POST'])
def rec():
    data = request.get_json(force=True)
    return jsonify(recommend(int(data["budget"])))

# 🔥 RUN
if __name__ == '__main__':
    port = int(os.environ.get("PORT", 81))
    app.run(host="0.0.0.0", port=port)