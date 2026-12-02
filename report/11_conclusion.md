# 11 Conclusion

This project built a cloud-deployed intrusion detection system for NSL-KDD: four deep learning models and three classical baselines trained on the same data, the best model served through a containerised FastAPI service behind an Nginx load balancer, prediction logs stored in AWS S3, metrics shown in Grafana, and automatic redeployment to an Oracle Cloud VM through GitHub Actions.

On the official KDDTest+ file all sensible models reach about 74-78% accuracy, far below the 99%+ seen on validation data, because the test file contains attacks absent from training. Among the models compared so far, deep learning is competitive with the classical models (the DNN is best, Naive Bayes clearly weakest); the final ranking including CNN-LSTM and LSTM is in `results/model_comparison.md`. Rare classes (R2L, U2R) remain the main weakness and are the natural target for future work, together with oversampling, newer datasets such as CICIDS2017, and real-time streaming input.

On the cloud side, the project combines storage (S3 with a least-privilege IAM user), on-demand GPU training, containerisation, load balancing and simulated scaling, IaaS deployment, monitoring and CI/CD in one pipeline.
