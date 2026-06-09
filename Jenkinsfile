pipeline {
    agent none

    options {
        skipDefaultCheckout(true)
    }

    parameters {
        booleanParam(
            name: 'BUILD_RELEASE_INTEGRITY',
            defaultValue: false,
            description: 'Generate and archive release-integrity.json after verification.'
        )
    }

    environment {
        PYTHONDONTWRITEBYTECODE = '1'
        PYTHONPATH = 'src'
    }

    stages {
        stage('Cross-platform verification') {
            matrix {
                axes {
                    axis {
                        name 'PLATFORM'
                        values 'windows', 'linux', 'macos'
                    }
                    axis {
                        name 'PYTHON_VERSION'
                        values '3.11', '3.12', '3.13'
                    }
                }

                agent {
                    label "${PLATFORM} && python-${PYTHON_VERSION}"
                }

                stages {
                    stage('Checkout') {
                        steps {
                            checkout scm
                        }
                    }

                    stage('Compile and test') {
                        steps {
                            script {
                                if (env.PLATFORM == 'windows') {
                                    bat '''
                                        python --version
                                        python -m compileall -q src tests tools
                                        python -m unittest discover -s tests -v
                                    '''
                                } else {
                                    sh '''
                                        python --version
                                        python -m compileall -q src tests tools
                                        python -m unittest discover -s tests -v
                                    '''
                                }
                            }
                        }
                    }
                }
            }
        }

        stage('Release integrity') {
            when {
                expression {
                    params.BUILD_RELEASE_INTEGRITY
                }
            }

            agent {
                label 'linux && python-3.13'
            }

            stages {
                stage('Verify release source') {
                    steps {
                        checkout scm
                        sh '''
                            python --version
                            python -m compileall -q src tests tools
                            python -m unittest discover -s tests -v
                        '''
                    }
                }

                stage('Build integrity manifest') {
                    steps {
                        sh 'python tools/build_release_integrity.py'
                        archiveArtifacts(
                            artifacts: 'release-integrity.json',
                            fingerprint: true,
                            onlyIfSuccessful: true
                        )
                    }
                }
            }
        }
    }
}
