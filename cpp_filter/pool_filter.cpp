#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>

#ifdef _WIN32
#define EXPORT __declspec(dllexport)
#else
#define EXPORT
#endif

extern "C" {

struct PoolInputC {
    double reserve_usd;
    double volume_24h_usd;
    double fdv_usd;
    double trade_size_usd;
};

struct PoolVerdictC {
    double slippage_one_way_pct;
    double exitable_usd;
    double vol_to_liq_ratio;
    double fdv_to_liq_ratio;
    int32_t health_score;
    int32_t passed_filter;
    int32_t flag_bits; // bit0=THIN, bit1=HIGH_SLIP, bit2=WASH_VOL, bit3=FAKE_FDV
};

EXPORT double score_pools_batch(
    const PoolInputC* inputs,
    PoolVerdictC* outputs,
    int32_t count
) {
    auto t0 = std::chrono::high_resolution_clock::now();
    for (int32_t i = 0; i < count; ++i) {
        double reserve = std::max(0.0, inputs[i].reserve_usd);
        double vol = std::max(0.0, inputs[i].volume_24h_usd);
        double fdv = std::max(0.0, inputs[i].fdv_usd);
        double trade_sz = std::max(1.0, inputs[i].trade_size_usd);

        double half_depth = std::max(1.0, reserve * 0.5);
        double slip = (trade_sz / (half_depth + trade_sz)) * 100.0;
        double rt_loss = std::min(99.0, slip * 1.95);
        double exitable = std::round(trade_sz * (1.0 - rt_loss / 100.0) * 100.0) / 100.0;

        double vol_liq = vol / std::max(1.0, reserve);
        double fdv_liq = (fdv > 0.0) ? (fdv / std::max(1.0, reserve)) : 0.0;

        int32_t flags = 0;
        int32_t passed = 1;
        if (reserve < 10000.0) { flags |= 1; passed = 0; }
        if (slip > 5.0) { flags |= 2; passed = 0; }
        if (vol_liq > 35.0 && reserve < 50000.0) { flags |= 4; passed = 0; }
        if (fdv_liq > 150.0 && reserve < 25000.0) { flags |= 8; passed = 0; }

        int32_t score = 100
            - static_cast<int32_t>(std::min(50.0, slip * 5.0))
            - (vol_liq > 35.0 ? 25 : 0)
            - (reserve < 10000.0 ? 35 : 0);
        score = std::max(0, std::min(100, score));

        outputs[i].slippage_one_way_pct = std::round(slip * 100.0) / 100.0;
        outputs[i].exitable_usd = exitable;
        outputs[i].vol_to_liq_ratio = std::round(vol_liq * 100.0) / 100.0;
        outputs[i].fdv_to_liq_ratio = std::round(fdv_liq * 100.0) / 100.0;
        outputs[i].health_score = score;
        outputs[i].passed_filter = passed;
        outputs[i].flag_bits = flags;
    }
    auto t1 = std::chrono::high_resolution_clock::now();
    std::chrono::duration<double, std::micro> us = t1 - t0;
    return us.count();
}

}
