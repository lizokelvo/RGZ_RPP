from flask import Flask, request, jsonify

app = Flask(__name__)

RATES = {
    "USD": 100.01,
    "EUR": 105.50,
}


@app.route("/rate", methods=["GET"])
def rate():
    currency = request.args.get("currency")
    try:
        if currency not in RATES:
            return jsonify({"message": "UNKNOWN CURRENCY"}), 400
        return jsonify({"rate": RATES[currency]}), 200
    except Exception:
        return jsonify({"message": "UNEXPECTED ERROR"}), 500


if __name__ == "__main__":
    app.run(port=5001, debug=True)
