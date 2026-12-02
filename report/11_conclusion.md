# 11 Conclusion

This project built a cloud-deployed intrusion detection system for NSL-KDD: four deep learning models and three classical baselines trained on the same data, the main CNN-LSTM model served through a containerised FastAPI service behind an Nginx load balancer, prediction logs stored in AWS S3, metrics shown in Grafana, and automatic redeployment to an Oracle Cloud VM through GitHub Actions.

On the official KDDTest+ file all sensible models reach about 74-78% accuracy, far below the 99%+ seen on validation data, because the test file contains attacks absent from training. Deep learning is competitive with the classical models: the DNN is best (78.1% accuracy), the CNN-LSTM is the best of the convolutional and recurrent models (75.3%), and Naive Bayes is clearly weakest (56.1%). The full ranking is in Section 6.5 and `results/model_comparison.md`. Rare classes (R2L, U2R) remain the main weakness and are the natural target for future work, together with oversampling, newer datasets such as CICIDS2017, and real-time streaming input.

On the cloud side, the project combines storage (S3 with a least-privilege IAM user), on-demand GPU training, containerisation, load balancing and simulated scaling, IaaS deployment, monitoring and CI/CD in one pipeline.
