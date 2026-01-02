import numpy as np
from flask import Flask,request,render_template, jsonify
import pickle
import requests
from datetime import datetime, date as _date, timedelta

flask_app = Flask(__name__)
model = pickle.load(open("model.pkl","rb"))

@flask_app.route("/")
def home():
    return render_template("index.html")


@flask_app.route('/location')
def location_page():
    return render_template('location.html')


@flask_app.route('/soil')
def soil_page():
    return render_template('soil.html')

@flask_app.route("/predict",methods = ["POST"])
def predict():
    float_feature = [float(x) for x in request.form.values()]
    features = [np.array(float_feature)]
    prediction = model.predict(features)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.is_json:
        return jsonify({'prediction': str(prediction[0])})
    return render_template("index.html", prediction_text=f"Predicted Crop: {prediction[0]}")


def fetch_weather_for_date(lat, lon, date_str, days=30):
    """Fetch basic daily weather (max/min temp, precipitation) for given date using open-meteo archive API.
    Returns dict with keys or {'error': '...'} on failure.
    """
    try:
        try:
            req_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except Exception:
            return {'error': 'Invalid date format for weather fetch; expected YYYY-MM-DD'}

        min_allowed = _date(1940, 1, 1)
        max_allowed = _date.today()
        used_date = req_date
        note = None
        if req_date < min_allowed:
            used_date = min_allowed
            note = f'requested date {req_date.isoformat()} is earlier than allowed ({min_allowed.isoformat()}); using {used_date.isoformat()}'
        elif req_date > max_allowed:
            used_date = max_allowed
            note = f'requested date {req_date.isoformat()} is later than allowed ({max_allowed.isoformat()}); using {used_date.isoformat()}'

        try:
            start_date = used_date - timedelta(days=days-1)
        except Exception:
            start_date = used_date

        url = (
            "https://archive-api.open-meteo.com/v1/archive"
            f"?latitude={lat}&longitude={lon}&start_date={start_date.isoformat()}&end_date={used_date.isoformat()}"
            "&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&timezone=UTC"
        )
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return {'error': f'Weather API returned status {resp.status_code}: {resp.text}'}
        data = resp.json()
        daily = data.get('daily')
        if not daily:
            return {'error': 'Weather API response missing "daily" data', 'raw': data}
        temps_max = daily.get('temperature_2m_max', [])
        temps_min = daily.get('temperature_2m_min', [])
        precip = daily.get('precipitation_sum', [])

        temps = []
        for i in range(min(len(temps_max), len(temps_min))):
            try:
                temps.append((temps_max[i] + temps_min[i]) / 2.0)
            except Exception:
                continue
        avg_temp = sum(temps) / len(temps) if temps else None

        try:
            precipitation_total = sum(float(x) for x in precip) if precip else 0.0
        except Exception:
            precipitation_total = None

        resp_obj = {
            'requested_date': date_str,
            'used_date': used_date.isoformat(),
            'days': days,
            'avg_temp': avg_temp,
            'precipitation_mm': precipitation_total,
            'raw': daily
        }
        if note:
            resp_obj['note'] = note
        return resp_obj
    except requests.exceptions.RequestException as re:
        return {'error': f'Network error when fetching weather: {str(re)}'}
    except Exception as e:
        return {'error': str(e)}


def predict_crops_from_weather(weather, latitude=None, longitude=None, requested_date=None):
    """Simple heuristic to rank crops from weather metrics.
    This is a lightweight rule-based fallback until a dedicated model is available.
    """
    crop_profiles = [
        {'name': 'Rice', 'temp': (22, 32), 'precip_min': 5, 'zone': 'tropical'},
        {'name': 'Maize', 'temp': (18, 30), 'precip_min': 1, 'zone': 'subtropical'},
        {'name': 'Wheat', 'temp': (10, 25), 'precip_min': 0, 'zone': 'temperate'},
        {'name': 'Chickpea', 'temp': (15, 28), 'precip_min': 0, 'zone': 'temperate'},
        {'name': 'Cotton', 'temp': (20, 35), 'precip_min': 0.5, 'zone': 'subtropical'},
        {'name': 'Lentil', 'temp': (10, 25), 'precip_min': 0, 'zone': 'temperate'},
        {'name': 'Mungbean', 'temp': (20, 32), 'precip_min': 0.5, 'zone': 'tropical'},
        {'name': 'Sugarcane', 'temp': (25, 35), 'precip_min': 2, 'zone': 'tropical'},
        {'name': 'Potato', 'temp': (10, 22), 'precip_min': 1, 'zone': 'temperate'},
        {'name': 'Sunflower', 'temp': (20, 30), 'precip_min': 0, 'zone': 'subtropical'}
    ]

    avg_temp = weather.get('avg_temp')
    precip = weather.get('precipitation_mm')
    days = weather.get('days', 1) or 1
    precip_daily = None
    try:
        if precip is not None:
            precip_daily = float(precip) / float(days)
    except Exception:
        precip_daily = None

    zone = None
    try:
        if latitude is not None:
            latf = float(latitude)
            alat = abs(latf)
            if alat <= 23.5:
                zone = 'tropical'
            elif alat <= 40:
                zone = 'subtropical'
            else:
                zone = 'temperate'
    except Exception:
        zone = None

    month = None
    used_date = weather.get('used_date') or requested_date
    if used_date:
        try:
            month = int(used_date.split('-')[1])
        except Exception:
            month = None

    scores = []
    for p in crop_profiles:
        tmin, tmax = p['temp']
        if avg_temp is None:
            temp_score = 0.5
        else:
            if tmin <= avg_temp <= tmax:
                temp_score = 1.0
            else:
                dist = min(abs(avg_temp - tmin), abs(avg_temp - tmax))
                temp_score = max(0.0, 1.0 - (dist / 30.0))

        if precip_daily is None:
            precip_score = 0.5
        else:
            need = p.get('precip_min', 0)
            if need <= 0:
                precip_score = 1.0
            else:
                if precip_daily >= need:
                    precip_score = 1.0
                else:
                    precip_score = max(0.0, precip_daily / (need * 2.0))

        score = temp_score * 0.65 + precip_score * 0.35

        if zone and p.get('zone'):
            if p['zone'] == zone:
                score *= 1.15
            else:
                score *= 0.95

        if p['name'] == 'Rice' and month and month in (6,7,8,9):
            score *= 1.2

        try:
            if latitude is not None and longitude is not None:
                latn = float(latitude)
                lonn = float(longitude)
                offset = (((abs(latn)*1000) + (abs(lonn)*1000)) % 11) / 100.0
                score += offset * 0.01
        except Exception:
            pass
        scores.append({'name': p['name'], 'score': score})

    total = sum(max(0, s['score']) for s in scores)
    if total <= 0:
        top = [{'name': 'Rice', 'probability': 34}, {'name': 'Maize', 'probability': 33}, {'name': 'Wheat', 'probability': 33}]
        return top

    ranked = sorted(scores, key=lambda x: x['score'], reverse=True)
    top3 = ranked[:3]
    top_sum = sum(t['score'] for t in top3)
    results = []
    for t in top3:
        prob = int(round((t['score'] / top_sum) * 100)) if top_sum > 0 else int(round((t['score'] / total) * 100))
        results.append({'name': t['name'], 'probability': prob})

    s = sum(r['probability'] for r in results)
    if s != 100 and results:
        diff = 100 - s
        results[0]['probability'] += diff

    return results


@flask_app.route('/predict_crops', methods=['POST'])
def predict_crops():
    """Endpoint expects JSON: {date: 'YYYY-MM-DD', latitude: float, longitude: float}
    Returns JSON with weather summary and top-3 crop suggestions with probabilities.
    """
    try:
        payload = request.get_json() or {}
        date_str = payload.get('date')
        lat_raw = payload.get('latitude')
        lon_raw = payload.get('longitude')

        if not date_str:
            return jsonify({'error': 'Missing "date" in request'}), 400
        if lat_raw is None or lon_raw is None or str(lat_raw).strip() == '' or str(lon_raw).strip() == '':
            return jsonify({'error': 'Missing latitude or longitude in request'}), 400

        try:
            datetime.strptime(date_str, '%Y-%m-%d')
        except Exception:
            return jsonify({'error': 'Invalid date format, expected YYYY-MM-DD'}), 400

        try:
            lat = float(lat_raw)
            lon = float(lon_raw)
        except Exception:
            return jsonify({'error': 'Invalid latitude/longitude values; must be numbers'}), 400

        flask_app.logger.info('Predict crops request: date=%s lat=%s lon=%s', date_str, lat, lon)
        weather = fetch_weather_for_date(lat, lon, date_str, days=30)
        if 'error' in weather:
            flask_app.logger.error('Weather fetch failed: %s', weather)
            return jsonify({'error': 'Weather fetch failed', 'details': weather.get('error'), 'raw': weather.get('raw')}), 500

        crops = predict_crops_from_weather(weather, latitude=lat, longitude=lon, requested_date=date_str)
        resp = {
            'weather': weather,
            'crops': crops,
            'location': {'latitude': lat, 'longitude': lon},
            'requested_date': date_str
        }
        flask_app.logger.info('Predict result: %s', {'location': resp['location'], 'used_date': weather.get('used_date'), 'avg_temp': weather.get('avg_temp')})
        return jsonify(resp)
    except Exception as e:
        flask_app.logger.exception('Unhandled exception in /predict_crops')
        return jsonify({'error': 'Internal server error', 'details': str(e)}), 500

if __name__ == '__main__':
    flask_app.run(debug=True,port=5003)