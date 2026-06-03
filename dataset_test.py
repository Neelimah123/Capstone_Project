import pandas as pd
import numpy as np
from evaluation import evaluate_answer

# Load dataset
data = pd.read_csv("mohler_dataset.csv")

# Select important columns
data = data[['question','instructor_answer','student_answer','score_avg']]

pred = []
human = []

for i,row in data.iterrows():

    ref = str(row['instructor_answer'])
    student = str(row['student_answer'])

    human_score = float(row['score_avg'])

    predicted_marks, _, _, _, _, _ = evaluate_answer(student, ref, 5)

    pred.append(predicted_marks)
    human.append(human_score)


pred = np.array(pred)
human = np.array(human)

mae = np.mean(np.abs(pred - human))

print("Total answers:",len(data))
print("Average Human Score:",human.mean())
print("Average Predicted Score:",pred.mean())
print("Mean Absolute Error:",mae)