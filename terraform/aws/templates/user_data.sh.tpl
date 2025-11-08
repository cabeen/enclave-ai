#!/bin/bash
set -e

# User data script for Enclave AI EC2 instance
# This runs on first boot to prepare the instance

echo "=== Enclave AI Instance Bootstrap ==="
echo "Starting at $(date)"

# Update system
echo "Updating system packages..."
apt-get update
apt-get upgrade -y

# Install basic utilities
echo "Installing utilities..."
apt-get install -y \
  curl \
  wget \
  git \
  vim \
  htop \
  tmux \
  jq \
  unzip \
  ca-certificates \
  gnupg \
  lsb-release

# Format and mount data volume if not already mounted
echo "Setting up data volume..."
DATA_DEVICE="/dev/nvme1n1"  # Adjust if needed
DATA_MOUNT="/mnt/data"

if [ -b "$DATA_DEVICE" ]; then
  # Check if filesystem exists
  if ! blkid "$DATA_DEVICE"; then
    echo "Formatting data volume..."
    mkfs.ext4 "$DATA_DEVICE"
  fi

  # Create mount point
  mkdir -p "$DATA_MOUNT"

  # Mount volume
  if ! mountpoint -q "$DATA_MOUNT"; then
    echo "Mounting data volume..."
    mount "$DATA_DEVICE" "$DATA_MOUNT"

    # Add to fstab for persistence
    if ! grep -q "$DATA_DEVICE" /etc/fstab; then
      UUID=$(blkid -s UUID -o value "$DATA_DEVICE")
      echo "UUID=$UUID $DATA_MOUNT ext4 defaults,nofail 0 2" >> /etc/fstab
    fi
  fi

  # Set permissions
  chown -R ubuntu:ubuntu "$DATA_MOUNT"
fi

# Create application directories
echo "Creating application directories..."
mkdir -p /opt/enclave-ai
mkdir -p "$DATA_MOUNT/mongodb"
mkdir -p "$DATA_MOUNT/postgres"
mkdir -p "$DATA_MOUNT/backups"
chown -R ubuntu:ubuntu /opt/enclave-ai
chown -R ubuntu:ubuntu "$DATA_MOUNT"

# Install Docker (we'll do this via main.sh install, but prep here)
echo "Docker will be installed via main.sh install command"

# Set hostname
echo "Setting hostname..."
hostnamectl set-hostname ${project_name}

# Create marker file
echo "Bootstrap completed at $(date)" > /var/log/enclave-ai-bootstrap.log
echo "=== Bootstrap Complete ==="
