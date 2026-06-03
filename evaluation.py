import re
import nltk
from nltk.corpus import stopwords
from sentence_transformers import SentenceTransformer, util
from sklearn.feature_extraction.text import TfidfVectorizer

try:
    stop_words = set(stopwords.words("english"))
except LookupError:
    nltk.download("stopwords", quiet=True)
    stop_words = set(stopwords.words("english"))

model = None


def get_model():
    global model
    if model is None:
        model = SentenceTransformer("all-MiniLM-L6-v2")
    return model

# TEXT CLEANING
def clean_text(text):
    if not text:
        return ""
    text = str(text).lower()
    text = re.sub(r'[^a-zA-Z0-9\s]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

# KEYWORD EXTRACTION
def extract_keywords(text):
    words = clean_text(text).split()
    keywords = [w for w in words if w not in stop_words]
    return set(keywords)

# KEYWORD COVERAGE
def keyword_coverage(student_answer, keywords):

    if len(keywords) == 0:
        return 0

    student_words = set(student_answer.split())
    matched = keywords.intersection(student_words)

    return len(matched) / len(keywords)

# TFIDF SIMILARITY
def tfidf_similarity(student_answer, model_answer):
    vectorizer = TfidfVectorizer()
    tfidf = vectorizer.fit_transform([student_answer, model_answer])
    similarity_matrix = (tfidf * tfidf.T).toarray()
    score = similarity_matrix[0][1]
    return score

# SBERT SIMILARITY
def sbert_similarity(student_answer, model_answer):
    encoder = get_model()
    emb1 = encoder.encode(student_answer, convert_to_tensor=True)
    emb2 = encoder.encode(model_answer, convert_to_tensor=True)
    similarity = util.cos_sim(emb1, emb2)
    return float(similarity[0][0])

# LENGTH SCORE
def length_score(student_answer, model_answer):
    """
    Calculates a score based on the answer length relative to the model answer's length.
    This version is more forgiving to concise answers.
    """
    student_words = len(student_answer.split())
    model_words = len(model_answer.split())

    if model_words == 0:
        return 1.0 if student_words == 0 else 0.0

    ratio = student_words / model_words

    # If the student's answer is at least 60% of the model answer's length,
    # they get a full score for length. This rewards conciseness.
    score = ratio / 0.6 if ratio < 0.6 else 1.0
    return min(score, 1.0)

# FEEDBACK GENERATION
def generate_feedback(sbert_score, tfidf_score, keyword_score, length_score):
    feedback = []

    if sbert_score > 0.75:
        feedback.append("Good conceptual similarity with the model answer.")
    elif sbert_score > 0.5:
        feedback.append("Concept is partially correct but could be improved.")
    else:
        feedback.append("Conceptual similarity with the model answer is low.")

    if keyword_score > 0.6:
        feedback.append("Important keywords are well covered.")
    else:
        feedback.append("Try including more relevant technical keywords.")

    if length_score < 0.5:
        feedback.append("Answer is too short. Provide more explanation.")
    elif length_score > 0.9:
        feedback.append("Answer length is sufficient.")

    return " ".join(feedback)

# MAIN EVALUATION
def evaluate_answer(student_answer, model_answer, max_marks):

    student_answer = clean_text(student_answer)
    model_answer = clean_text(model_answer)

    if not student_answer:
        return 0.0, "Answer is empty or unreadable.", 0.0, 0.0, 0.0, 0.0
    if not model_answer:
        return 0.0, "Model answer is empty or unreadable.", 0.0, 0.0, 0.0, 0.0

    keywords = extract_keywords(model_answer)

    kw_score = keyword_coverage(student_answer, keywords)
    tfidf_score = tfidf_similarity(student_answer, model_answer)
    sbert_score = sbert_similarity(student_answer, model_answer)
    len_score = length_score(student_answer, model_answer)

    final_similarity = (
        0.7 * sbert_score +
        0.1 * tfidf_score +
        0.1 * kw_score +
        0.1 * len_score
    )

    marks = round(final_similarity * max_marks, 2)

    feedback = generate_feedback(
        sbert_score,
        tfidf_score,
        kw_score,
        len_score
    )

    return marks, feedback, sbert_score, tfidf_score, kw_score, len_score
