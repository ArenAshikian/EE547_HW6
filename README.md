# EE 547 Homework 6

This repository contains my submission for **EE 547 Homework 6: Simple Frontend and Serverless**.

There are two parts in this homework:

- **q1/** - ArXiv Paper Browser
- **q2/** - Earthquake Data Pipeline

## Folder Structure

```text
.
├── README.md
├── q1/
└── q2/
```

## Part 1 - ArXiv Paper Browser

In `q1/`, I built a simple frontend for browsing ArXiv papers.

Main ideas:
- Flask app with Jinja2 templates
- Server-rendered pages for papers, detail, and search
- Static JavaScript for login, category browsing, live search, and expanding paper details
- DynamoDB-backed paper data

## Part 2 - Earthquake Data Pipeline

In `q2/`, I built a small serverless pipeline on AWS.

Main ideas:
- Fetch earthquake data from the USGS feed
- Store raw data in S3
- Process records with Lambda
- Save structured earthquake records in DynamoDB
- Expose query endpoints through API Gateway

## Notes

- Q1 contains the web app files needed for the ArXiv browser
- Q2 contains the three Lambda handler files and a separate README for the earthquake pipeline
- The detailed Q2 explanation is in `q2/README.md`

## Submission Contents

### q1
- `app.py`
- `Dockerfile`
- `requirements.txt`
- `static/app.js`
- `static/style.css`
- `templates/base.html`
- `templates/papers.html`
- `templates/detail.html`
- `templates/search.html`
- `templates/_paper_card.html`

### q2
- `fetch.py`
- `process.py`
- `query.py`
- `README.md`

## Running

### q1
From inside `q1/`:

```bash
pip install -r requirements.txt
python app.py
```

### q2
Q2 was deployed using AWS Lambda, S3, DynamoDB, API Gateway, and EventBridge.

## Author

Aren Ashikian
