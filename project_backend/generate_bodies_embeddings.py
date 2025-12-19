import torch
import torchreid
from torchvision import transforms
from PIL import Image
import numpy as np
import os
import pickle

# === Load pre-trained ReID model ===
model = torchreid.models.build_model(
    name='osnet_x0_25', num_classes=1000, pretrained=True
)
model.eval()

transform = transforms.Compose([
    transforms.Resize((256, 128)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225])
])

known_bodies = {}

root_dir = "known_bodies"

for emp_folder in os.listdir(root_dir):
    emp_path = os.path.join(root_dir, emp_folder)
    if not os.path.isdir(emp_path):
        continue

    features = []
    for img_name in os.listdir(emp_path):
        if not img_name.lower().endswith((".jpg", ".png", ".jpeg")):
            continue
        img_path = os.path.join(emp_path, img_name)
        img = Image.open(img_path).convert("RGB")
        img_tensor = transform(img).unsqueeze(0)
        with torch.no_grad():
            feat = model(img_tensor)
        features.append(feat.cpu().numpy())

    if features:
        known_bodies[emp_folder] = np.mean(features, axis=0)

with open("body_embeddings.pkl", "wb") as f:
    pickle.dump(known_bodies, f)

print(f"✅ Saved embeddings for {len(known_bodies)} employees.")
