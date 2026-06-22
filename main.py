import python_weather
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List

# --- АВТОПАТЧ ДЛЯ ЗАЩИТЫ ОТ ОШИБОК БИБЛИОТЕКИ (Kind Error) ---
try:
    from python_weather.enums import Kind


    @classmethod
    def safe_missing(cls, value):
        return cls.CLOUDY


    Kind._missing_ = safe_missing
except Exception as patch_error:
    print(f"Ошибка инициализации патча: {patch_error}")
# ------------------------------------------------

app = FastAPI(title="Максимально детальное Weather API")


# Схема для хранения почасового среза внутри дня (для полноты картины)
class HourlySnapshot(BaseModel):
    time: str  # Время (например, 06:00, 12:00)
    temperature: int  # Температура в этот час
    feels_like: int  # По ощущениям
    description: str  # Описание погоды в этот час
    humidity: int  # Влажность в %
    precipitation: float  # Осадки (в мм)
    pressure: int  # Давление
    wind_speed: int  # Скорость ветра


# Схема со ВСЕЙ информацией по каждому дню
class FullDailyForecast(BaseModel):
    date: str
    avg_temperature: int  # Средняя температура
    min_temperature: int  # Минимальная температура за сутки
    max_temperature: int  # Максимальная температура за сутки

    # Астрономические данные (доступны напрямую в DailyForecast)
    astronomy_sunrise: str  # Восход солнца
    astronomy_sunset: str  # Закат солнца
    astronomy_moonrise: str  # Восход луны
    astronomy_moonset: str  # Закат луны

    # Сводные показатели за сутки (вычисленные из почасовых данных)
    max_wind_speed: int  # Максимальный ветер за сутки
    avg_humidity: int  # Средняя влажность за сутки
    total_precipitation: float  # Общие осадки за сутки

    # Почасовая детализация для этого дня
    hourly_details: List[HourlySnapshot]


# Главный ответ API
class UltimateWeatherResponse(BaseModel):
    city: str
    current_temperature: int
    feels_like: int
    description: str
    humidity: int
    wind_speed: int
    wind_direction: str
    visibility: int
    forecast: List[FullDailyForecast]


@app.get("/weather", response_model=UltimateWeatherResponse)
async def get_weather(city: str):
    try:
        async with python_weather.Client(unit=python_weather.METRIC) as client:
            weather = await client.get(city)

            days_forecast = []
            for daily in weather:
                # 1. Собираем массивы данных из почасовых прогнозов внутри текущего дня
                hourly_list = []
                temps = []
                wind_speeds = []
                humidities = []
                precipitations = []

                for hourly in daily:
                    temps.append(hourly.temperature)
                    wind_speeds.append(hourly.wind_speed)
                    humidities.append(hourly.humidity)
                    precipitations.append(getattr(hourly, 'precipitation', 0.0))

                    # Сохраняем каждый час в массив для детального JSON
                    hourly_list.append(
                        HourlySnapshot(
                            time=str(hourly.time),
                            temperature=hourly.temperature,
                            feels_like=hourly.feels_like,
                            description=str(hourly.description),
                            humidity=hourly.humidity,
                            precipitation=float(getattr(hourly, 'precipitation', 0.0)),
                            pressure=getattr(hourly, 'pressure', 0),
                            wind_speed=hourly.wind_speed
                        )
                    )

                # 2. Считаем агрегированные метрики за день
                min_temp = min(temps) if temps else daily.temperature
                max_temp = max(temps) if temps else daily.temperature
                max_wind = max(wind_speeds) if wind_speeds else 0
                avg_hum = sum(humidities) // len(humidities) if humidities else 0
                total_precip = sum(precipitations) if precipitations else 0.0

                # 3. Наполняем модель дня абсолютно всеми полями
                days_forecast.append(
                    FullDailyForecast(
                        date=str(daily.date),
                        avg_temperature=daily.temperature,
                        min_temperature=min_temp,
                        max_temperature=max_temp,

                        # Извлекаем астрономию (у объекта daily есть эти свойства)
                        astronomy_sunrise=str(getattr(daily, 'sunrise', 'N/A')),
                        astronomy_sunset=str(getattr(daily, 'sunset', 'N/A')),
                        astronomy_moonrise=str(getattr(daily, 'moonrise', 'N/A')),
                        astronomy_moonset=str(getattr(daily, 'moonset', 'N/A')),

                        max_wind_speed=max_wind,
                        avg_humidity=avg_hum,
                        total_precipitation=round(total_precip, 2),
                        hourly_details=hourly_list
                    )
                )

            return UltimateWeatherResponse(
                city=city,
                current_temperature=weather.temperature,
                feels_like=weather.feels_like,
                description=str(weather.description),
                humidity=weather.humidity,
                wind_speed=weather.wind_speed,
                wind_direction=str(weather.wind_direction),
                visibility=weather.visibility,
                forecast=days_forecast
            )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Не удалось получить погоду: {str(e)}")