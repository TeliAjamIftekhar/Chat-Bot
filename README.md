# LangChain Chatbot

A Streamlit chat app with a LangChain agent that can answer general questions,
search the web with Tavily, and look up current weather with Open-Meteo. The
chat model uses LangChain's OpenAI-compatible client, including support for
providers such as Groq.

## Requirements

- Python 3.15 or later for local development
- [uv](https://docs.astral.sh/uv/) for dependency and environment management
- Docker, if running the container
- An API key from the model provider
- A Tavily API key to enable web search (optional; web search is disabled
  without it)

## Configuration

The app reads these environment variables:

| Variable | Required | Default / behavior |
| --- | --- | --- |
| `OPENAI_API_KEY` | Yes | Provider API key. The app stops with an error if it is missing. |
| `OPENAI_MODEL` | No | `openai/gpt-oss-120b` |
| `OPENAI_BASE_URL` | No | If omitted and the key starts with `gsk_`, the app uses Groq's OpenAI-compatible endpoint. Otherwise the LangChain client default is used. |
| `TAVILY_API_KEY` | No | Enables agent web search. Without it, chat and weather remain available. |

For local development, create a `.env` file in the project directory:

```dotenv
OPENAI_API_KEY=replace_with_your_provider_api_key
TAVILY_API_KEY=replace_with_your_tavily_api_key
# Optional for an OpenAI-compatible provider:
# OPENAI_BASE_URL=https://api.example.com/v1
# OPENAI_MODEL=your-model-name
```

Web search uses Tavily's API. Create a key in the Tavily dashboard and check
its current free-tier quota and terms. Weather lookup uses Open-Meteo
geocoding and forecast APIs; no API key is configured by this app for those
requests. Check Open-Meteo's current usage terms for your use case.

Never commit `.env` or put API keys in the Docker image. The repository's
`.gitignore` and `.dockerignore` exclude `.env`. If a key is accidentally
shared or committed, revoke it with the provider and create a replacement.

## Run locally

From the project directory:

```powershell
uv sync
uv run streamlit run main.py
```

Open [http://localhost:8501](http://localhost:8501). To stop the app, press
`Ctrl+C` in the terminal.

Run the focused tool tests with:

```powershell
uv run python -m unittest discover -s tests
```

## Run with Docker

Build the image from the project directory:

```powershell
docker build -t langchain-chatbot:latest .
```

Run it, providing the local `.env` file at runtime:

```powershell
docker run --rm --name chatbot -p 8501:8501 --env-file .env langchain-chatbot:latest
```

Open [http://localhost:8501](http://localhost:8501). The app listens on
`0.0.0.0:8501` inside the container; publishing port `8501` makes it available
on the host. To stop the container, press `Ctrl+C`.

For a detached container that restarts automatically:

```powershell
docker run -d --name chatbot --restart unless-stopped --env-file .env -p 8501:8501 langchain-chatbot:latest
```

View logs and stop/remove that container with:

```powershell
docker logs --tail 50 chatbot
docker stop chatbot
docker rm chatbot
```

## Push the image to Amazon ECR

These commands use account `334590195171`, region `us-east-1`, and repository
`langchainchat-bot`. Change them if your AWS account or repository differs.
The ECR repository must already exist.

First authenticate Docker to ECR:

```powershell
$registry = "334590195171.dkr.ecr.us-east-1.amazonaws.com"
aws ecr get-login-password --region us-east-1 |
  docker login --username AWS --password-stdin $registry
```

Build and tag the image for that repository, then push it. This block can be
run independently of the login block:

```powershell
$registry = "334590195171.dkr.ecr.us-east-1.amazonaws.com"
docker build -t langchain-chatbot:latest .
docker tag langchain-chatbot:latest "${registry}/langchainchat-bot:latest"
docker push "${registry}/langchainchat-bot:latest"
```

The IAM identity used for the push needs permissions like these (scope the
repository actions to the repository being used):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "ecr:GetAuthorizationToken",
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "ecr:BatchCheckLayerAvailability",
        "ecr:CompleteLayerUpload",
        "ecr:InitiateLayerUpload",
        "ecr:PutImage",
        "ecr:UploadLayerPart"
      ],
      "Resource": "arn:aws:ecr:us-east-1:334590195171:repository/langchainchat-bot"
    }
  ]
}
```

For EC2 image pulls, grant `ecr:GetAuthorizationToken` on `*` and
`ecr:BatchCheckLayerAvailability`, `ecr:BatchGetImage`, and
`ecr:GetDownloadUrlForLayer` on the same repository ARN. Do not put AWS access
keys in the image.

## Deploy on Amazon EC2 (Amazon Linux 2023)

### 1. Prepare the instance and permissions

- Launch an Amazon Linux 2023 EC2 instance in the same AWS region as the ECR
  repository.
- Attach an EC2 IAM role that allows pulling from
  `arn:aws:ecr:us-east-1:334590195171:repository/langchainchat-bot`. The role
  also needs `ecr:GetAuthorizationToken` on `*`. Use an instance role rather
  than storing long-lived AWS access keys on the instance.
- In the instance security group, allow SSH (TCP 22) only from your IP.
  For a temporary test, allow TCP 8501 only from your IP. Do not expose SSH
  or the Streamlit port to the entire internet unless you understand and
  accept the risk.
- Ensure the instance can reach AWS ECR and the model provider over HTTPS.

### 2. Install Docker and pull the image

Connect to the instance over SSH, then run these commands in the EC2 shell:

```bash
sudo dnf update -y
sudo dnf install -y docker
sudo systemctl enable --now docker
```

Confirm the EC2 role is available, authenticate to ECR, and pull the image:

```bash
aws sts get-caller-identity
aws ecr get-login-password --region us-east-1 |
  sudo docker login --username AWS --password-stdin 334590195171.dkr.ecr.us-east-1.amazonaws.com
sudo docker pull 334590195171.dkr.ecr.us-east-1.amazonaws.com/langchainchat-bot:latest
```

If `get-caller-identity` reports missing credentials, attach the IAM role to
the EC2 instance and retry. Do not work around this by copying personal AWS
credentials onto the server.

### 3. Configure the model API key and start the app

Create a restricted environment file on the instance. Enter the key in the
editor; do not paste it into a command, source file, or this README.

```bash
sudo mkdir -p /opt/chatbot
sudo chmod 700 /opt/chatbot
sudo nano /opt/chatbot/app.env
```

Add the following line in the editor, replacing the placeholder with your
provider key:

```dotenv
OPENAI_API_KEY=replace_with_your_provider_api_key
```

Save and exit, then start the container:

```bash
sudo chmod 600 /opt/chatbot/app.env
sudo docker run -d \
  --name chatbot \
  --restart unless-stopped \
  --env-file /opt/chatbot/app.env \
  -p 8501:8501 \
  334590195171.dkr.ecr.us-east-1.amazonaws.com/langchainchat-bot:latest
```

Check that it is running and that Streamlit responds:

```bash
sudo docker ps --filter name=chatbot
sudo docker logs --tail 50 chatbot
curl -I http://localhost:8501/_stcore/health
```

From your computer, open `http://EC2_PUBLIC_IPV4:8501` (use the instance's
public IPv4 address, not its `172.31.x.x` private address). The health check
should return HTTP 200. If the page cannot be reached, check the security
group's inbound TCP 8501 rule and use your current public IP as its source.

For a production-facing deployment, avoid exposing Streamlit directly over
plain HTTP. Put it behind HTTPS using a domain and a reverse proxy or a managed
load balancer, and restrict network access appropriately.

### 4. Update the deployed image

After building and pushing a new image with the same ECR tag, run on EC2:

```bash
sudo docker pull 334590195171.dkr.ecr.us-east-1.amazonaws.com/langchainchat-bot:latest
sudo docker rm -f chatbot
sudo docker run -d \
  --name chatbot \
  --restart unless-stopped \
  --env-file /opt/chatbot/app.env \
  -p 8501:8501 \
  334590195171.dkr.ecr.us-east-1.amazonaws.com/langchainchat-bot:latest
```

## Troubleshooting

- **Missing `OPENAI_API_KEY`:** Confirm the environment file exists and was
  passed to Docker with `--env-file`. Recreate the container after changing
  the file; a running container does not automatically reload it.
- **Model request errors or a long spinner:** Check `sudo docker logs chatbot`,
  confirm the key and model are valid for your provider, and make sure EC2 can
  reach the provider over HTTPS. Requests have a 30-second timeout.
- **ECR `AccessDenied`:** Verify the identity in use and grant the required
  ECR permissions to that identity. EC2 pulls should use the attached instance
  role; local pushes use the AWS identity configured on your computer.
- **ECR network/TLS errors:** Check outbound HTTPS connectivity, proxy
  configuration, and network/firewall rules for Docker and the EC2 instance.
- **Browser cannot connect:** Verify `sudo docker ps`, check container logs,
  test the local health URL on EC2, and confirm the security group allows
  inbound TCP 8501 from your IP.
