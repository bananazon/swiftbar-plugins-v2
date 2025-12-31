from dataclasses import dataclass
from enum import Enum


# ---------- Pollutants ----------
@dataclass(frozen=True)
class Pollutant:
    name: str
    molecular_weight: float  # g/mol


class Pollutants(Enum):
    O3 = Pollutant(name="Ozone", molecular_weight=48.00)
    NO2 = Pollutant(name="Nitrogen Dioxide", molecular_weight=46.0055)
    SO2 = Pollutant(name="Sulfur Dioxide", molecular_weight=64.066)
    CO = Pollutant(name="Carbon Monoxide", molecular_weight=28.01)
    NH3 = Pollutant(name="Ammonia", molecular_weight=17.031)


# ---------- AQI Mode ----------
class AQIMode(Enum):
    PHYSICAL = "physical"  # use actual weather temp/pressure
    AQI = "aqi"  # standard 25°C / 1 atm


# ---------- AQI helper class ----------
class AQI:
    """
    Gas concentration conversions and AQI helpers.
    """

    STANDARD_TEMP_C = 25.0
    STANDARD_PRESSURE_HPA = 1013.25

    # ---------- Pressure helpers ----------
    @staticmethod
    def hpa_to_atm(hpa: float) -> float:
        """Convert hPa (millibar) to atm."""
        return hpa / AQI.STANDARD_PRESSURE_HPA

    # ---------- Gas law ----------
    @classmethod
    def molar_volume(cls, temp_c: float, pressure_hpa: float) -> float:
        """Calculate ideal gas molar volume in L/mol."""
        pressure_atm = cls.hpa_to_atm(pressure_hpa)
        return 24.45 * ((273.15 + temp_c) / 298.15) / pressure_atm

    # ---------- Conversions ----------
    @classmethod
    def ugm3_to_ppm(
        cls,
        ugm3: float,
        pollutant: Pollutants,
        *,
        mode: AQIMode = AQIMode.AQI,
        temp_c: float | None = None,
        pressure_hpa: float | None = None,
    ) -> float:
        if mode == AQIMode.AQI:
            temp_c = cls.STANDARD_TEMP_C
            pressure_hpa = cls.STANDARD_PRESSURE_HPA
        else:
            if temp_c is None or pressure_hpa is None:
                raise ValueError(
                    "Temperature and pressure must be provided in PHYSICAL mode"
                )

        mv = cls.molar_volume(temp_c, pressure_hpa)
        mw = pollutant.value.molecular_weight
        return ugm3 * mv / (mw * 1000)

    @classmethod
    def ppm_to_ugm3(
        cls,
        ppm: float,
        pollutant: Pollutants,
        *,
        mode: AQIMode = AQIMode.AQI,
        temp_c: float | None = None,
        pressure_hpa: float | None = None,
    ) -> float:
        if mode == AQIMode.AQI:
            temp_c = cls.STANDARD_TEMP_C
            pressure_hpa = cls.STANDARD_PRESSURE_HPA
        else:
            if temp_c is None or pressure_hpa is None:
                raise ValueError(
                    "Temperature and pressure must be provided in PHYSICAL mode"
                )

        mv = cls.molar_volume(temp_c, pressure_hpa)
        mw = pollutant.value.molecular_weight
        return ppm * mw * 1000 / mv

    @classmethod
    def ugm3_to_ppb(cls, *args, **kwargs) -> float:
        return cls.ugm3_to_ppm(*args, **kwargs) * 1000

    @classmethod
    def ppb_to_ugm3(cls, *args, **kwargs) -> float:
        return cls.ppm_to_ugm3(args[0] / 1000, *args[1:], **kwargs)

    @staticmethod
    def ppm_to_ppb(ppm: float) -> float:
        return ppm * 1000

    @staticmethod
    def ppb_to_ppm(ppb: float) -> float:
        return ppb / 1000
