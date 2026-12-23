pipeline {
    agent any
    triggers { pollSCM('H/2 * * * *') }
    environment { IMAGE = "safeship-api:${env.BUILD_NUMBER}" }

    stages {
        stage('Test') {
            steps {
                sh '''
                    python3 -m venv venv
                    . venv/bin/activate
                    pip install -r app/requirements.txt -r app/requirements-dev.txt
                    cd app && python -m pytest -q
                '''
            }
        }
        stage('Build') {
            steps { sh 'docker build -t $IMAGE app/' }
        }
        stage('Smoke test') {
            steps {
                sh '''
                    docker run -d --name smoke-$BUILD_NUMBER $IMAGE
                    sleep 5
                    docker exec smoke-$BUILD_NUMBER python -c "import urllib.request; urllib.request.urlopen('http://localhost:5000/health')"
                '''
            }
            post { always { sh 'docker rm -f smoke-$BUILD_NUMBER || true' } }
        }
    }
}
