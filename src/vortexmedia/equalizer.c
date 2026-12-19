/* Stereo transposed direct-form II peaking filters, one state per channel.
   The caller owns all delay lines. No allocation or locking in the audio loop. */
#include <math.h>
#ifdef _WIN32
__declspec(dllexport)
#endif
void filter_stereo(float *pcm, int frames, const double *coeff, double *state) {
    double gain = state[36];
    for (int frame = 0; frame < frames; frame++, pcm += 2) {
        double left = pcm[0], right = pcm[1];
        for (int i = 0; i < 9; ++i) {
            const double *c = coeff + i * 5;
            double *z = state + i * 4;
            if (c[0] == 0) continue;
            double l = c[0] * left + z[0];
            double r = c[0] * right + z[2];
            z[0] = c[1] * left  - c[3] * l + z[1];
            z[1] = c[2] * left  - c[4] * l;
            z[2] = c[1] * right - c[3] * r + z[3];
            z[3] = c[2] * right - c[4] * r;
            left = l;
            right = r;
        }
        /* Linked peak limiter with immediate attack and gradual recovery. */
        double peak = fmax(fabs(left), fabs(right));
        gain += (1.0 - gain) * 0.0002;
        if (peak * gain > 1.0) gain = 1.0 / peak;
        pcm[0] = (float)(left * gain);
        pcm[1] = (float)(right * gain);
    }
    state[36] = gain;
}
