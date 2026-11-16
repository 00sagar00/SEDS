# app.py
import pickle
import numpy as np
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS
from messageTokenize import extract_features
from newReadM import get_email_data, move_email_to_spam
from emailParameters import show_email_parameter

# Setup logging
logging.basicConfig(
    filename='spam_detector.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

app = Flask(__name__)
CORS(app)


# -----------------------------------------------------------
# Model Loader Function
# -----------------------------------------------------------
def load_model(model_path="spam_classifier.pkl"):
    with open(model_path, "rb") as f:
        model_data = pickle.load(f)
    return model_data


try:
    model_data = load_model()
    logging.info("Model loaded successfully.")
except FileNotFoundError:
    logging.critical("Model file (spam_classifier.pkl) not found. Exiting.")
    exit(1)
except Exception as e:
    logging.exception("Error loading model: %s", e)
    exit(1)

# -----------------------------------------------------------
# Hybrid Spam Classifier Functions (Integrated)
# -----------------------------------------------------------
SPAM_WORDS = {
    # Financial scam words
    "win", "w!n", "w1n",
    "free", "fr£e", "fr33",
    "prize", "pr!ze",
    "congratulations", "c0ngratulat!ons",
    "offer", "0ffer",
    "claim", "cl@im",
    "lottery", "l0ttery",
    "limited-offers", "l!mited-0ffers",
    # Money-related trigger words
    "cash", "c@sh", "money", "m0ney",
    "rich", "r!ch", "wealth", "w3alth",
    "earnings", "earn!ngs", "income", "!ncome",
    "bonus", "b0nus", "profit", "pr0fit",
    # Urgency and manipulation words
    "urgent", "urg3nt", "immediate", "!mmediate",
    "now", "n0w", "today", "t0day",
    "limited", "l!mited", "exclusive", "exclu$ive",
    "opportunity", "opportun!ty", "rare", "r@re",
    # Deceptive invitation words
    "exclusive", "exc!usive", "guaranteed", "guaranteeed",
    "million", "m!llion", "billion", "b!llion",
    "secret", "s3cret", "confidential", "c0nfidential",
    # Fake reward words
    "reward", "rew@rd", "gift", "g!ft",
    "surprise", "surpr!se", "winner", "w!nner",
    "special", "spec!al", "discount", "d!scount",
    # Scam trigger phrases
    "you've won", "y0u've won", "you are selected",
    "you are a winner", "instant", "!nstant",
    "click here", "cl!ck here", "act now", "act n0w",
    # Investment and fake opportunity words
    "investment", "!nvestment", "startup", "st@rtup",
    "crypto", "crypt0", "blockchain", "bl0ckchain",
    "get rich", "g3t rich", "passive income", "pass!ve income",
    # Personal data fishing words
    "verify", "ver!fy", "confirm", "c0nfirm",
    "account", "acc0unt", "login", "l0gin",
    "update", "upd@te", "security", "secur!ty"
}


def count_uppercase_words(text):
    words = text.split()
    return sum(1 for word in words if word.isupper())


def apply_static_rules(email):
    subject = email['headers'].get('Subject', '')
    body = email['body'] if email['body'] else ''
    num_links = email['link_count']
    num_attachments = email['attachment_count']
    spam_points = 0

    body_word_count = len(body.split())
    if (not body.strip() or body_word_count < 20) and (num_links > 0 or num_attachments > 0):
        spam_points += 2

    matching_spam_words = [word for word in SPAM_WORDS if word.lower() in subject.lower()]
    if matching_spam_words:
        points_to_add = 2 if len(matching_spam_words) <= 3 else 3
        spam_points += points_to_add
    if count_uppercase_words(subject) > 3:
        spam_points += 1

    if not subject.strip():
        spam_points += 1

    if num_links > 3 or num_attachments >= 2:
        spam_points += 1

    max_points = 7
    confidence = min(spam_points / max_points, 1.0)
    is_spam = spam_points >= 3
    return is_spam, confidence


def apply_naive_bayes(features, model_data):
    # Extract model components.
    prob_token_spam = model_data["prob_token_spam"]
    prob_token_ham = model_data["prob_token_ham"]
    prob_all_tokens = model_data["prob_all_tokens"]
    PROB_SPAM = model_data["prior_spam"]
    PROB_HAM = model_data["prior_ham"]

    log_spam = features.dot(np.log(prob_token_spam) - np.log(prob_all_tokens) + np.log(PROB_SPAM))
    log_ham = features.dot(np.log(prob_token_ham) - np.log(prob_all_tokens) + np.log(PROB_HAM))
    log_difference = abs(log_spam - log_ham)
    confidence = min(1.0, log_difference / 30.0)
    is_spam = log_spam > log_ham
    return is_spam, confidence, (log_spam, log_ham)


def classify_email(email, email_text, model_data):
    features = extract_features(email_text)
    body_word_count = len(email_text.split())

    if body_word_count >= 30:
        nb_is_spam, nb_confidence, log_values = apply_naive_bayes(features, model_data)
        return {
            "is_spam": bool(nb_is_spam),
            "confidence": float(nb_confidence),
            "method": "Naive Bayes (sufficient body)",
        }
    else:
        nb_is_spam, nb_confidence, log_values = apply_naive_bayes(features, model_data)
        rule_is_spam, rule_confidence = apply_static_rules(email)
        if nb_is_spam == rule_is_spam:
            final_decision = nb_is_spam
            confidence = max(nb_confidence, rule_confidence)
            method = "Both classifiers agree"
        elif abs(nb_confidence - rule_confidence) > 0.3:
            if nb_confidence > rule_confidence:
                final_decision = nb_is_spam
                confidence = nb_confidence
                method = "Naive Bayes (higher confidence)"
            else:
                final_decision = rule_is_spam
                confidence = rule_confidence
                method = "Static rules (higher confidence)"
        else:
            if rule_is_spam and rule_confidence >= 0.5:
                final_decision = True
                confidence = rule_confidence
                method = "Rules overriding (spam detected)"
            else:
                final_decision = False
                confidence = max(nb_confidence, rule_confidence)
                method = "Defaulting to ham (uncertain classification)"
        return {
            "is_spam": bool(final_decision),
            "confidence": float(confidence),
            "method": method,
        }


# -----------------------------------------------------------
# Flask API Endpoints
# -----------------------------------------------------------
@app.route('/')
def index():
    return "Spam Mail Detection API is running with Hybrid Classifier!"


@app.route('/predict_batch', methods=['POST'])
def predict_batch():
    try:
        data = request.get_json()
        imap_username = data.get("imap_username")
        imap_password = data.get("imap_password")
        if not imap_username or not imap_password:
            logging.error("IMAP credentials not provided.")
            return jsonify({"error": "IMAP credentials not provided"}), 400

        email_data = get_email_data(imap_username, imap_password)
        if not email_data:
            logging.error("No unseen emails found.")
            return jsonify({"error": "No unseen emails found"}), 400

        # email_bodies = get_clean_body(imap_username, imap_password)  # No use
        email_parameters = show_email_parameter(email_data)            # Build email parameters form email data

        results = []
        for i in range(len(email_data)):
            email_text = email_data[i].get('body', '')
            email_for_hybrid = {
                'headers': email_parameters[i].get('Headers', {}),
                'body': email_parameters[i].get('Body', ''),
                'link_count': email_parameters[i].get('Links', 0),
                'attachment_count': email_parameters[i].get('Attachments', 0)
            }
            classification_result = classify_email(email_for_hybrid, email_text, model_data)
            final_prediction = "SPAM" if classification_result["is_spam"] else "HAM"

            # Automatically move the email if predicted as SPAM.
            auto_moved = False
            if final_prediction == "SPAM":
                move_email_to_spam(email_data[i]['email_id'], imap_username, imap_password)
                auto_moved = True

            result_dict = {
                "Email_ID": email_data[i]['email_id'],
                "Email": email_parameters[i]['Email'],
                "Headers": email_parameters[i]['Headers'],
                "Body": email_parameters[i]['Body'],
                "Links": email_parameters[i]['Links'],
                "Attachments": email_parameters[i]['Attachments'],
                "Prediction": final_prediction,
                "auto_moved": auto_moved,
                "Classification_Details": classification_result
            }
            # Console output for debugging.
            print(f"--- Email {result_dict['Email_ID']} Prediction ---")
            print(f"From: {result_dict['Headers'].get('From', 'N/A')}")
            print(f"Subject: {result_dict['Headers'].get('Subject', 'N/A')}")
            print(f"Prediction: {result_dict['Prediction']}")
            print(f"Auto Moved: {result_dict['auto_moved']}")
            print(f"Confidence: {result_dict['Classification_Details']['confidence']:.4f}")
            print(f"Method: {result_dict['Classification_Details']['method']}")
            # optional
            # print(f"Links: {result_dict['Links']}")
            # print(f"Attachments: {result_dict['Attachments']}")
            print("-" * 100)
            results.append(result_dict)

        return jsonify({"results": results})
    except Exception as e:
        logging.exception("An unexpected error occurred: %s", e)
        return jsonify({"error": "An unexpected error occurred"}), 500


@app.route('/move_email', methods=['POST'])
def move_email():
    try:
        data = request.get_json()
        imap_username = data.get("imap_username")
        imap_password = data.get("imap_password")
        email_id = data.get("email_id")
        if not imap_username or not imap_password or not email_id:
            logging.error("Missing required parameters for moving email.")
            return jsonify({"error": "Missing required parameters"}), 400
        success = move_email_to_spam(email_id, imap_username, imap_password)
        if success:
            return jsonify({"status": "Email moved to spam."})
        else:
            return jsonify({"error": "Failed to move email to spam."}), 500
    except Exception as e:
        logging.exception("Error in /move_email: %s", e)
        return jsonify({"error": "An unexpected error occurred"}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5001)
