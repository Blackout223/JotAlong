"""Word lists behind the rules. Extending these is the easiest way to improve model-free notes."""

STOPWORDS = frozenset(
    """a about above across actually after again against ago all almost along already also although always am an and
another any anybody anyone anything anyway are aren't around as ask at away back basically be became because
become been before began behind being below best better between big bit both bring but by call called came can
can't cannot case certain come comes coming could couldn't course create did didn't different do does doesn't
doing don't done down during each easy either else end enough especially etc even ever every everybody
everyone everything exactly example fact far few find fine first for from full further gave get gets getting
give given go goes going gone gonna good got gotta great had happen happens hard has have haven't having he
hello help her here here's hey hi him his how however i i'd i'll i'm i've if important in inside instead into
is isn't it it's its itself just keep kind knew know known last later least left less let let's like likely
literally little long look looking looks lot lots made make makes making many may maybe me mean means might
mind minute more most much must my myself name need needs never new next nice no nobody non none not nothing
now number of off often oh ok okay old on once one ones only onto or other others our out over own part people
per perhaps place point possible pretty probably put quick quickly quite rather real really remember right run
said same saw say saying says second see seen set several shall she should show side simple simply since
single small so some somebody someone something sometimes soon sort start started still stuff such sure take
taken takes talk talked talking tell than thank thanks that that's the their them then there there's these
they they're thing things think this those though three through time times to today together told too took top
toward tried try trying turn two type um uh under understand until up upon us use used useful uses using
usually value various very via video wanna want wanted wants was wasn't watch way ways we we'll we're we've
welcome well went were weren't what what's whatever when where whether which while who whole whose why will
with within without won't word work works would wouldn't write yeah yes yet you you'd you'll you're you've
your yours yourself lesson lecture section module tutorial click button screen page basic able add added allow
allows change check easier else's happening instructor learn learned learning start stop bunch chapter correct
dive else ends entire figure folks forward gives guys hope hopefully idea inside interesting jump level line
list main moment move moving note okay opposed order particular pause pick problem question questions ready
reason recap result seconds similar step steps straight summary super takeaway term terms terminal thanks
topic typical understanding wait week wrong year years bye cover covered covers exam""".split()
)

# Kept as the display form. Matching ignores case except for names that are also plain English words.
TOOLS = """
AWS|Amazon Web Services;Azure;Google Cloud|GCP;IAM;VPC;EC2;S3;RDS;Lambda|AWS Lambda;CloudFormation;CloudWatch;
CloudFront;CloudTrail;DynamoDB;Route 53;EKS;ECS;Fargate;SQS;SNS;API Gateway;Elastic Load Balancer|ELB;Docker;
Docker Compose;Dockerfile;Kubernetes|K8s;kubectl;Helm;Istio;Podman;containerd;etcd;Terraform;OpenTofu;Ansible;Puppet;
Pulumi;Jenkins;GitHub Actions;GitLab CI|GitLab;Argo CD|ArgoCD;CircleCI;Git;GitHub;Bitbucket;Prometheus;Grafana;
Elasticsearch;Logstash;Kibana;Splunk;Datadog;Nagios;Linux;Ubuntu;Debian;CentOS;Red Hat|RHEL;Windows Server;macOS;Bash;
PowerShell;systemd;Vim;tmux;SSH;TLS;SSL;DNS;DHCP;HTTP;HTTPS;TCP;UDP;BGP;OSPF;NAT;VPN;Nginx;HAProxy;Tomcat;Python;
JavaScript;TypeScript;Java;Kotlin;Golang;Ruby;PHP;C++;C#;SQL;HTML;CSS;JSON;YAML;XML;Node.js|NodeJS;npm;Next.js;Angular;
Vue.js|Vue;Svelte;Django;FastAPI;Spring Boot;Ruby on Rails;Laravel;.NET;PostgreSQL|Postgres;MySQL;MariaDB;MongoDB;Redis;
SQLite;Cassandra;Kafka;RabbitMQ;GraphQL;gRPC;REST API|RESTful;OAuth;JWT;SAML;LDAP;Active Directory;Wireshark;Nmap;
Metasploit;Burp Suite;Kali Linux;NumPy;pandas;PyTorch;TensorFlow;scikit-learn;Jupyter;Hugging Face;LangChain;Hadoop;
Airflow;Snowflake;Databricks;dbt;Tableau;Power BI;VS Code|Visual Studio Code;IntelliJ;Postman;Figma;Jira;Vault|
HashiCorp Vault
"""
# Ordinary words when written in lower case, so these only count when capitalised as here.
CASED_TOOLS = """Go;Rust;React;Swift;Flask;Express;Chef;Consul;Packer;Vagrant;Apache;Excel;Notion;Spark;Unity;Spring"""

# Command line programs and the words that commonly follow them. Speech such as "docker is a tool" must
# not become a command, so a spoken command only counts when a known word follows.
COMMANDS: dict[str, str] = {
    "kubectl": "get describe apply create delete run logs exec expose scale rollout edit config explain drain "
    "cordon uncordon taint label annotate top port-forward cp auth set patch replace cluster-info version",
    "docker": "run build pull push ps images exec stop start rm rmi logs inspect network volume compose login tag "
    "swarm service info stats commit history",
    "git": "init clone add commit push pull fetch merge rebase checkout switch branch status log diff stash reset "
    "revert tag remote cherry-pick config restore",
    "terraform": "init plan apply destroy validate fmt state import output workspace show taint refresh",
    "helm": "install upgrade uninstall repo search list rollback template create lint status history",
    "aws": "configure s3 ec2 iam sts lambda eks ecr rds cloudformation ecs logs ssm dynamodb",
    "gcloud": "init auth config compute container projects run",
    "az": "login group vm aks storage network",
    "npm": "install init run start test publish update audit ci",
    "npx": "create-react-app create-next-app",
    "yarn": "add install build dev",
    "pip": "install freeze uninstall list show",
    "apt": "install update upgrade remove search",
    "apt-get": "install update upgrade remove",
    "yum": "install update remove",
    "dnf": "install update remove",
    "brew": "install update upgrade services",
    "systemctl": "start stop restart reload status enable disable daemon-reload list-units",
    "kubeadm": "init join reset token upgrade",
    "minikube": "start stop delete status dashboard service",
    "ansible": "all",
    "vagrant": "up ssh halt destroy init",
    "cargo": "new build run test add",
    "go": "mod",
    "dotnet": "new build run add publish",
}
# Programs whose lines on screen are commands. Too ambiguous to recognise in speech.
SCREEN_COMMANDS = frozenset(COMMANDS) | frozenset(
    """ls cd mkdir rm cp mv cat grep awk sed chmod chown sudo ssh scp curl wget tar ps kill top htop df du mount ping
ip ifconfig netstat ss dig nslookup traceroute nmap python python3 node java javac mvn gradle make gcc pip3 uv
ansible-playbook ansible-galaxy ansible-vault journalctl service crontab export echo source touch find xargs
head tail vim vi nano less useradd usermod passwd iptables ufw psql mysql mongo redis-cli eksctl k9s openssl
rsync tmux screen conda poetry pytest ollama hydra john hashcat gobuster msfconsole docker-compose podman
crictl etcdctl helmfile Get-ChildItem Get-Service Get-Process Set-Location New-Item Install-Module""".split()
)

# Written in capitals wherever they stand. Leaves out those that are also words, such as "os" and "id".
ACRONYMS = """API APIs CPU GPU SDK CLI URL URLs CIDR ARN WAF SIEM EC2 VPN CI CD CSV PDF UI RAM SSD USB LAN MFA
2FA SSO XSS CSRF RSA AES GDPR NLP ML AI LLM LLMs RGB CRUD ORM IDE"""
