import pandas as pd
import numpy as np
from nltk.stem import PorterStemmer
from nltk.corpus import stopwords
from nltk.tokenize import word_tokenize
from bs4 import BeautifulSoup
import re
# import nltk if not downloaded nltk_data


def extract_features(email_text, vocab_path='preProcessing/word-by-id.csv', vocab_size=2500):
    # Load the vocabulary from CSV file.
    vocab_df = pd.read_csv(vocab_path)
    word_to_id = dict(zip(vocab_df.VOCAB_WORD, vocab_df.WORD_ID))

    # Initialize stemmer and stopwords.
    stemmer = PorterStemmer()
    stop_words = set(stopwords.words('english'))

    # Remove HTML tags.
    soup = BeautifulSoup(email_text, 'html.parser')
    cleaned_text = soup.get_text()

    # Remove punctuation while preserving apostrophes.
    cleaned_text = re.sub(r"[^\w\s']", '', cleaned_text)

    # Convert text to lowercase.
    cleaned_text = cleaned_text.lower()

    # Tokenize the cleaned text.
    words = word_tokenize(cleaned_text)

    # Filter out stopwords and non-alphabetic tokens, then apply stemming.
    filtered_words = [stemmer.stem(word) for word in words if word not in stop_words and word.isalpha()]

    # Create a binary feature vector of length vocab_size.
    features = np.zeros(vocab_size)
    for word in filtered_words:
        if word in word_to_id:
            idx = word_to_id[word]
            if idx < vocab_size:
                features[idx] = 1
    return features


if __name__ == "__main__":
    sample_email = "This is a test email. Congratulations, you won a prize!"
    features = extract_features(sample_email)
    print("Feature vector shape:", features.shape)
    print(features)
    print("Sample email:", sample_email)
