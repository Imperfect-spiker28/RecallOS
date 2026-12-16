pipeline {
  agent any
  stages {
    stage('RecallOS') {
      steps { sh 'pip install -e . pytest && pytest -q' }
    }
  }
}
