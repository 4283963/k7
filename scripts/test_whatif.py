#!/usr/bin/env python3
"""测试 What-If 预测 API"""
import sys
sys.path.insert(0, '.')

from api.main import app
import httpx
from httpx import ASGITransport

transport = ASGITransport(app=app)
client = httpx.Client(transport=transport, base_url="http://test")

# 测试健康检查
response = client.get('/api/health')
print('Health Check:', response.json())

# 加载网络拓扑
with open('data/stations.csv', 'rb') as sf, open('data/edges.csv', 'rb') as ef:
    files = {
        'stations_file': ('stations.csv', sf, 'text/csv'),
        'edges_file': ('edges.csv', ef, 'text/csv')
    }
    response = client.post('/api/topology/load', files=files)
print('Load Topology:', response.json().get('message'))

# 测试 What-If 预测
response = client.post('/api/whatif/predict', json={
    'timestamp': '08:30',
    'failed_stations': ['S003', 'S013'],
    'prediction_horizons': [5, 15, 30]
})
result = response.json()
print('\nWhat-If Predict Success:', result.get('success'))
print('Summary:', result.get('summary'))
print('Predictions keys:', list(result.get('predictions', {}).keys()))

if 'predictions' in result:
    for horizon in [5, 15, 30]:
        if horizon in result['predictions']:
            preds = result['predictions'][horizon]
            status_counts = {}
            for p in preds:
                status = p['status']
                status_counts[status] = status_counts.get(status, 0) + 1
            print(f'\n{horizon}min prediction ({len(preds)} stations):')
            print(f'  Status counts: {status_counts}')
            print(f'  Sample: {preds[:3]}')

print('\n✅ What-If API 测试完成！')
