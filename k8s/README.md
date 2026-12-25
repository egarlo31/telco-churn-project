# Kubernetes deployment (optional for local development)

Manifests are plain YAML and can be applied with `kubectl` or `kustomize` on
kind, minikube or any cluster.

## Prerequisites

- `kubectl`
- `kustomize` (or `kubectl apply -k`, which includes kustomize)
- a local cluster (kind or minikube) if you want to run it yourself
- Docker, to build the images

## 1. Build the images

Image tags are pinned in `k8s/kustomization.yaml` (`images:`, currently
`1.0.0`); `:latest` is deliberately not used, so a cluster cannot keep running
a stale image under `imagePullPolicy: IfNotPresent`. Bump `newTag` for each
release. `scripts/deploy-k8s.sh` reads the tags from that file and builds all
three images for you; to do it by hand:

```bash
docker build -t telco-churn/fastapi:1.0.0 .
docker build -f springboot/Dockerfile -t telco-churn/springboot:1.0.0 .
docker build -f frontend/Dockerfile -t telco-churn/frontend:1.0.0 .
```

With kind, load them into the cluster:

```bash
kind create cluster --name telco
kind load docker-image telco-churn/fastapi:1.0.0 --name telco
kind load docker-image telco-churn/springboot:1.0.0 --name telco
kind load docker-image telco-churn/frontend:1.0.0 --name telco
```

With minikube:

```bash
minikube start
eval "$(minikube docker-env)"   # build directly inside minikube's daemon
docker build -t telco-churn/fastapi:1.0.0 .
docker build -f springboot/Dockerfile -t telco-churn/springboot:1.0.0 .
docker build -f frontend/Dockerfile -t telco-churn/frontend:1.0.0 .
```

## 2. Create the secret

```bash
cp k8s/secret.example.yaml k8s/secret.yaml
# edit k8s/secret.yaml with a real password
kubectl apply -f k8s/secret.yaml
```

## 3. Deploy

```bash
kubectl apply -k k8s/
kubectl -n telco-churn rollout status deployment/springboot
```

Spring Boot runs the Flyway migrations on startup, so PostgreSQL is
initialized automatically.

## 4. Open the dashboard

The React/Nginx frontend is the browser entry point. Nginx proxies `/api/` to
the `springboot` Service, which the NetworkPolicies allow explicitly
(`allow-frontend-ingress`, `allow-frontend-egress`).

```bash
kubectl -n telco-churn port-forward svc/frontend 3000:8080
# open http://localhost:3000
```

The Service is also a NodePort (`30030`).

## 5. Access the API

```bash
# works with any cluster (kind, minikube, ...)
kubectl -n telco-churn port-forward svc/springboot 8080:8080
curl http://localhost:8080/api/health
curl http://localhost:8080/actuator/health
```

The Service is a NodePort (`30080`). It is directly reachable on the node only:
with minikube use `minikube service -n telco-churn springboot`; with kind, the
port-forward above is the simplest option (or recreate the cluster with
`extraPortMappings`).

## 6. Tear down

```bash
kubectl delete -k k8s/
kubectl delete -f k8s/secret.yaml
```

The PostgreSQL PersistentVolumeClaim keeps data after the StatefulSet is
deleted. Remove it explicitly if you want a clean database:

```bash
kubectl -n telco-churn delete pvc postgres-data-postgres-0
```
