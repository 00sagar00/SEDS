import pickle

# Load the trained model
with open("spam_classifier.pkl", "rb") as f:
  model_data = pickle.load(f)

# Retrieve the model from the dictionary
prob_token_spam = model_data["prob_token_spam"]
prob_token_ham = model_data["prob_token_ham"]
prob_all_tokens = model_data["prob_all_tokens"]
prior_ham = model_data["PROB_HAM"]
prior_spam = model_data["PROB_SPAM"]
vocabulary = set(model_data["vocabulary"])

# Print the model data
print("Model loaded successfully!")