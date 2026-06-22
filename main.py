import python_weather
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List

# --- ПОЧИНКА ОШИБКИ (MONKEY PATCHING) ---
# Динамически добавляем неизвестный код '149' в перечисление Kind библиотеки python_weather
try:
    # Создаем новое состояние "Облачно/Неизвестно" для кода 149
    # Так как enum в Python защищен от изменений, мы добавляем значение в его внутренний словарь _value2member_map_
    from python_weather.enums import Kind

    # Находим любое существующее похожее состояние (например, CLOUDY - Облачно)
    cloudy_member = Kind.CLOUDY

    # Привязываем код 149 к этому состоянию, чтобы библиотека не падала
    Kind._value2member_map_[149] = cloudy_member
except Exception as patch_error:
    print(f"Предупреждение при применении заплатки: {patch_error}")
# ----------------------------------------

app = FastAPI(title="Weather API via python_weather (Fixed)")


class DailyForecast(BaseModel):
    date: str
    temperature: int


class WeatherResponse(BaseModel):
    city: str
    current_temperature: int
    current_description: str
    forecast: List[DailyForecast]


@app.get("/weather", response_model=WeatherResponse)
async def get_weather(city: str):
    try:
        async with python_weather.Client(unit=python_weather.METRIC) as client:
            weather = await client.get(city)

            days_forecast = []
            for daily in weather:
                days_forecast.append(
                    DailyForecast(
                        date=str(daily.date),
                        temperature=daily.temperature
                    )
                )

            return WeatherResponse(
                city=city,
                current_temperature=weather.temperature,
                current_description=weather.description,
                forecast=days_forecast
            )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Не удалось получить погоду: {str(e)}")