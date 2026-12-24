pipeline {
    agent any
    options { disableConcurrentBuilds() }
    parameters { choice(name: 'FAILURE_RATE', choices: ['0', '0.5'], description: 'Demo: 0 = good release, 0.5 = bad release')
        choice(name: 'DELAY_MS', choices: ['0', '200', '800'], description: 'Demo: 800 = slow release') }
    triggers { pollSCM('H/2 * * * *') }
    environment {
        IMAGE = "safeship-api:${env.BUILD_NUMBER}"
        FAILURE = "${params.FAILURE_RATE ?: '0'}"
        DELAY = "${params.DELAY_MS ?: '0'}"
    }
    stages {
        stage('Test') {
            steps {
                sh '''
                    python3 -m venv venv
                    . venv/bin/activate
                    pip install -r app/requirements.txt -r app/requirements-dev.txt
                    (cd app && python -m pytest -q)
                    python -m pytest -q brain
                '''
            }
        }
        stage('Build') {
            steps { sh 'docker build -t $IMAGE app/' }
        }
        stage('Security scan') {
            steps {
                sh '''
                    docker save $IMAGE -o image.tar
                    docker run --rm -v "$WORKSPACE/image.tar:/image.tar:ro" -v trivy-cache:/root/.cache aquasec/trivy:0.69.3 image --input /image.tar --severity CRITICAL --ignore-unfixed --exit-code 1 --timeout 10m
                    rm image.tar
                '''
            }
        }
        stage('Deploy canary') {
            steps {
                sh '''
                    kind load docker-image $IMAGE --name safeship
                    kubectl set image deployment/safeship-canary api=$IMAGE
                    kubectl set env deployment/safeship-canary APP_VERSION=build-$BUILD_NUMBER FAILURE_RATE=$FAILURE DELAY_MS=$DELAY
                    kubectl scale deployment/safeship-canary --replicas=1
                    kubectl rollout status deployment/safeship-canary --timeout=120s
                '''
            }
        }
        stage('Release decision') {
            steps {
                sh '''
                    set +x
                    : > dropped.txt
                    while true; do
                        curl -s -o /dev/null -X POST localhost:30080/pay -H "Content-Type: application/json" -d '{"upi_id":"test@upi","amount":100}' || echo x >> dropped.txt
                        sleep 0.1
                    done &
                    TRAFFIC=$!
                    trap 'kill $TRAFFIC || true; echo "Dropped requests: $(wc -l < dropped.txt)"' EXIT
                    python3 -u brain/release_brain.py
                '''
            }
        }
    }
    post {
        failure { sh 'kubectl scale deployment/safeship-canary --replicas=0 || true' }
        always { archiveArtifacts artifacts: 'brain/reports/*.md', allowEmptyArchive: true }
    }
}
