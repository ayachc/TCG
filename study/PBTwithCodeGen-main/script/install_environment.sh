https_proxy=http://127.0.0.1:20171
http_proxy=http://127.0.0.1:20171
HTTP_PROXY=http://127.0.0.1:20171
HTTPS_PROXY=http://127.0.0.1:20171

conda create -n codepbt python=3.11 -y
conda activate codepbt
pip install -r requirements.txt