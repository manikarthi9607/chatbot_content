# Use a lightweight Python base image
FROM python:3.11-slim

# Set the working directory in the container
WORKDIR /app

# Copy requirements.txt and install the dependencies
# This is done first to leverage Docker's build cache
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy all other files from your project into the container
COPY . .

# Expose the port your Flask application runs on
# Flask defaults to port 5000
EXPOSE 5006

# Command to run the application when the container starts
CMD ["python", "app.py"]