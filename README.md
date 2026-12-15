# Nyaya Sahayak — Legal Q&A for Citizens

A legal question-answering assistant for Indian citizens. Ask a question in plain English or Kannada, and get a short, cited answer from the Bharatiya Nyaya Sanhita (BNS), Bharatiya Nagarik Suraksha Sanhita (BNSS), and the Consumer Protection Act, 2019.

> General legal information only — not legal advice.

## Features

- Legal Q&A with citations — answers cite exact section numbers (e.g. theft → BNS 303, murder → BNS 103, arrest rights → BNSS 47)
- 1,001 sections — 358 BNS + 531 BNSS + 112 CPA, verbatim Gazette text
- Hybrid retrieval — Boolean, TF-IDF, BM25, dense embeddings (FAISS), hybrid RRF + heading reranker
- Gemini AI — gemini-3.8-flash → 3.5-flash-lite → 3.5-flash automatic fallback, with template fallback if AI is unavailable
- Short answers — 2–4 bullet points max; unknown questions answer only "I don't know"
- Judgment summariser — TextRank vs T5/BART with ROUGE scores
- English + Kannada — ask in either language, get answers in either language
- Voice — mic input + spoken answers
- Upload — add your own judgment files to summarise, or act files to add sections
- Graphs, History, Settings — retrieval scores, ROUGE comparison, deletable chat history, Gemini API key settings

## Tech Stack

- Backend: FastAPI (Python), port 8000
- Frontend: React 18 + Vite + Tailwind CSS, port 5173
- Retrieval: scikit-learn TF-IDF, rank-bm25, FAISS + sentence-transformers
- AI: Google Gemini API
- Database: SQLite + JSON

## How to Run

1. Backend:
   cd backend
   pip install -r requirements.txt
   uvicorn main:app --reload --port 8000

2. Frontend:
   cd frontend
   npm install
   npm run dev

Open http://localhost:5173

3. Gemini API Key (optional, for AI answers)
Get a free key from Google AI Studio, paste it in Settings → Test Key in the app. Without a key, the app still works with template answers.

## Demo Questions

- What is the punishment for theft?
- My phone is defective, what can I do?
- What are my rights on arrest?
- ಕಳ್ಳತನಕ್ಕೆ ಶಿಕ್ಷೆ ಏನು?

## Project Structure

backend/     FastAPI app, retrieval, RAG, summariser
frontend/    React app
data/        1,001 legal sections + judgments


name: CI-CD

on: push

permissions:
  contents: read
  pages: write
  id-token: write

jobs:
  deploy:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v6

      - run: test -f index.html

      - uses: actions/configure-pages@v5

      - uses: actions/upload-pages-artifact@v4
        with:
          path: .

      - uses: actions/deploy-pages@v4

def lambda_handler(event, context):
    bucket = event['bucket']
    key = event['key']

    if not key.endswith('.txt'):
        raise Exception("Invalid file format")

    return {
        'bucket': bucket,
        'key': key,
        'status': 'Valid'
    }

import boto3

s3 = boto3.client('s3')

def lambda_handler(event, context):
    bucket = event['bucket']
    key = event['key']

    response = s3.get_object(
        Bucket=bucket,
        Key=key
    )

    data = response['Body'].read().decode('utf-8')
    processed_data = data.upper()

    return {
        'bucket': bucket,
        'processed_data': processed_data
    }

import boto3

s3 = boto3.client('s3')

def lambda_handler(event, context):
    bucket = event['bucket']
    data = event['processed_data']

    s3.put_object(
        Bucket=bucket,
        Key='output/output.txt',
        Body=data
    )

    return {
        'message': 'Output saved successfully'
    }
    ok

{
  "bucket": "serverless-lab-project",
  "key": "input/input.txt"
}

