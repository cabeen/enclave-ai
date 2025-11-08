# IAM Role for EC2 (needed for SSM, CloudWatch, and optionally Bedrock)
resource "aws_iam_role" "enclave_ai" {
  name = "${var.project_name}-instance-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Name = "${var.project_name}-instance-role"
  }
}

# Attach SSM policy for easier management
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.enclave_ai.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# Attach CloudWatch policy for logs
resource "aws_iam_role_policy_attachment" "cloudwatch" {
  role       = aws_iam_role.enclave_ai.name
  policy_arn = "arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy"
}

# Optional: Bedrock permissions
resource "aws_iam_role_policy" "bedrock" {
  count = var.enable_bedrock ? 1 : 0
  name  = "${var.project_name}-bedrock-policy"
  role  = aws_iam_role.enclave_ai.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream"
        ]
        Resource = "*"
      }
    ]
  })
}

# IAM Instance Profile
resource "aws_iam_instance_profile" "enclave_ai" {
  name = "${var.project_name}-instance-profile"
  role = aws_iam_role.enclave_ai.name
}

# EC2 Instance
resource "aws_instance" "enclave_ai" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  key_name               = var.ssh_key_name
  subnet_id              = aws_subnet.public.id
  vpc_security_group_ids = [aws_security_group.enclave_ai.id]
  iam_instance_profile   = aws_iam_instance_profile.enclave_ai.name

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.volume_size
    delete_on_termination = false
    encrypted             = true

    tags = {
      Name = "${var.project_name}-root-volume"
    }
  }

  user_data = templatefile("${path.module}/templates/user_data.sh.tpl", {
    project_name = var.project_name
  })

  tags = {
    Name = "${var.project_name}-instance"
  }

  lifecycle {
    ignore_changes = [
      user_data,
      ami
    ]
  }
}

# Additional EBS volume for database data
resource "aws_ebs_volume" "data" {
  availability_zone = aws_instance.enclave_ai.availability_zone
  size              = var.data_volume_size
  type              = "gp3"
  encrypted         = true

  tags = {
    Name = "${var.project_name}-data-volume"
  }
}

# Attach data volume
resource "aws_volume_attachment" "data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.data.id
  instance_id = aws_instance.enclave_ai.id
}

# Elastic IP (optional, provides static IP)
resource "aws_eip" "enclave_ai" {
  count    = var.enable_elastic_ip ? 1 : 0
  domain   = "vpc"
  instance = aws_instance.enclave_ai.id

  tags = {
    Name = "${var.project_name}-eip"
  }
}
