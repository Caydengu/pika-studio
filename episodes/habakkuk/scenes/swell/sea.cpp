// Directional deep-water surface for Habakkuk. Distances in metres, time in s.
// Each annulus has its own periodic domain. We sum in Lagrangian coordinates
// so that the short crests travel with the orbital motion of the long swell.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdint>
#include <memory>
#include <random>
#include <vector>

namespace {
using C = std::complex<float>;
constexpr float tau = 6.28318530718f, gravity = 9.81f;
constexpr int N = 512;
constexpr int count = N*N;
float square(float x) { return x*x; }
float ease(float x) {
    x = std::clamp(x,0.f,1.f);
    return x*x*(3-2*x);
}

// Positive exponent inverse transform with the normalization folded into
// the spectrum. Transform contiguous rows twice, transposing after each pass.
struct FFT {
    std::array<int,N> rev{};
    std::array<C,N> twiddle{};
    FFT() {
        for(int i=1;i<N;i++) rev[i] = (rev[i/2]>>1) | ((i&1)*(N/2));
        for(int m=1;m<N;m*=2) for(int j=0;j<m;j++)
            twiddle[m+j] = std::polar(1.f,tau*j/(2*m));
    }
    void pass(const C* src, C* dst) const {
        #pragma omp parallel for num_threads(4) schedule(static)
        for(int i=0;i<N;i+=16) {
            alignas(64) C tile[16][N];
            for(int r=0;r<16;r++) {
                auto a = tile[r];
                for(int j=0;j<N;j++) a[j] = src[(i+r)*N+rev[j]];
                for(int m=1;m<N;m*=2) for(int b=0;b<N;b+=2*m)
                    for(int j=0;j<m;j++) {
                        C u=a[b+j], v=a[b+j+m]*twiddle[m+j];
                        a[b+j]=u+v;
                        a[b+j+m]=u-v;
                    }
            }
            for(int j=0;j<N;j++) for(int r=0;r<16;r++)
                dst[j*N+i+r] = tile[r][j];
        }
    }
};

struct Mode {
    C pos, neg, orbital, lag, back;
    float k, omega;
    int i, opposite;
};

struct Sample {
    float h, compression, dx, dy, recent, old;
    Sample operator+(Sample b) const {
        return {h+b.h, compression+b.compression, dx+b.dx, dy+b.dy, recent+b.recent, old+b.old};
    }
    Sample operator*(float a) const {
        return {h*a, compression*a, dx*a, dy*a, recent*a, old*a};
    }
};

struct Band {
    float length, wavelength, power=0;
    std::vector<Mode> modes;
    std::vector<Sample> field;
    explicit Band(float length, float min_wave) : length(length), wavelength(min_wave), field(count) {}

    // Energy per d(kx)d(ky), with a peaked wind sea and oblique longer swell.
    static float spectrum(float k,float x,float y,float kp) {
        float sigma = k<kp ? .14f : .18f;
        float peak = std::exp(-.5f*square((std::sqrt(k/kp)-1)/(sigma*.5f)));
        float sea = std::exp(-1.25f*square(kp/k)) * std::pow(2.3f,peak);
        float spread = 2.1f+8.f*std::min(1.f,kp/k);
        float wind = std::pow(std::max(.0f,.85749f*x+.514496f*y),spread);
        float swell = std::exp(-.5f*square((k/.050f-1)/.23f))
                    * std::pow(std::max(.0f,.93969f*x-.342f*y),17.f);
        return (sea*wind*(1.f+.64f*ease(k-.17f)) + .065f*swell) / square(k*k);
    }

    void seed(std::mt19937& rng, float wind, float longest, double& variance, double& slope) {
        float dk=tau/length;
        float kp=gravity/square(.77f*wind);
        std::normal_distribution<float> normal;
        for(int j=0;j<N/2;j++) for(int i=1-N/2;i<N/2;i++) {
            if(j==0 && i<=0) continue;
            float r=std::sqrt(float(i*i+j*j)), k=r*dk;
            if(k>tau/wavelength || k<=tau/longest) continue;
            float x=i/r, y=j/r;
            auto random_wave = [&](float sx,float sy) {
                float scale=dk*std::sqrt(spectrum(k,sx,sy,kp));
                return C{normal(rng)*scale,normal(rng)*scale};
            };
            C pos=random_wave(x,y), neg=random_wave(-x,-y);
            float energy=2*(std::norm(pos)+std::norm(neg));
            variance+=energy;
            slope+=energy*k*k;
            power+=energy*k*k;
            float w=std::sqrt(gravity*k);
            // Two previous compression fields keep residual froth in the
            // moving surface coordinates after a breaker has passed.
            C lag=std::polar(1.f,.63f*w)+C(0,1)*std::polar(1.f,1.57f*w);
            modes.push_back({pos,neg,C(-y,x),lag,std::polar(1.f,-.63f*w)+C(0,1)*std::polar(1.f,-1.57f*w),k,w,j*N+((i+N)%N),((N-j)%N)*N+((N-i)%N)});
        }
    }

    void evolve(const FFT& fft, C* a, C* b, C* c, C* scratch, double t, bool probe) {
        std::fill(a,a+count,C{});
        std::fill(b,b+count,C{});
        std::fill(c,c+count,C{});
        #pragma omp parallel for num_threads(4) schedule(static)
        for(size_t m=0;m<modes.size();m++) {
            const Mode& q=modes[m];
            float phase=float(std::remainder(t*q.omega,6.283185307179586));
            C rot=std::polar(1.f,-phase);
            C p=q.pos*rot, n=q.neg*rot;
            C z=p+std::conj(n);
            C weights(1,q.k);
            // Pack two real fields into each complex inverse transform.
            a[q.i]=weights*z;
            a[q.opposite]=weights*std::conj(z);
            b[q.i]=q.orbital*z;
            b[q.opposite]=-q.orbital*std::conj(z);
            if(probe) continue;
            c[q.i]=(q.lag*p+q.back*std::conj(n))*q.k;
            c[q.opposite]=(q.lag*n+q.back*std::conj(p))*q.k;
        }
        for(auto src : {a,b,c}) {
            if(probe && src==c) break;
            fft.pass(src,scratch);
            fft.pass(scratch,src);
        }
        #pragma omp parallel for num_threads(4) schedule(static)
        for(int i=0;i<count;i++)
            field[i]={a[i].real(),a[i].imag(),b[i].real(),b[i].imag(),c[i].real(),c[i].imag()};
    }
    Sample at(float x,float y) const {
        float u=x*N/length, v=y*N/length;
        int i=std::floor(u), j=std::floor(v);
        u-=i;
        v-=j;
        // Interpolate the low bands with a cubic kernel. A bilinear
        // reconstruction leaves crease lines at the coarser lattice spacing.
        if (wavelength < 5) {
            int l=i&(N-1), r=(i+1)&(N-1), b=(j&(N-1))*N, t=((j+1)&(N-1))*N;
            return (field[b+l]*(1-u)+field[b+r]*u)*(1-v)
                 + (field[t+l]*(1-u)+field[t+r]*u)*v;
        }
        auto weights=[](float t) {
            float a=.5f*t*(1-t);
            return std::array<float,4>{a*(t-1), 1-t+a*(2-3*t), t+a*(3*t-1), -a*t};
        };
        auto wx=weights(u), wy=weights(v);
        Sample result{};
        for (int row=0;row<4;row++) {
            int offset=((j+row-1)&(N-1))*N;
            Sample s{};
            for (int col=0;col<4;col++)
                s=s+field[offset+((i+col-1)&(N-1))]*wx[col];
            result=result+s*wy[row];
        }
        return result;
    }
};

// Quintic spacing increases continuously toward the border. At center,
// sample more densely along the prevailing wind and resolve shorter waves.
struct Axis {
    float x, step;
    Axis(int i,int n,float width,float fraction) {
        float u=2.f*i/n-1;
        float d=std::abs(u);
        x=width*.5f*(fraction*u+(1-fraction)*u*square(square(d)));
        step=width/n*(fraction+(1-fraction)*5*square(square(d)));
    }
};

struct Sea {
    FFT fft;
    std::array<Band,4> bands;
    std::vector<C> temp;
    std::vector<Axis> xs, ys;
    float sigma, rms, chop, threshold, width;
    int n;

    Sea(float size,int n,float height,float wind,uint32_t seed) :
        bands{Band(2417,24),Band(839,8),Band(353,3.3f),Band(139,1.4f)}, temp(4*count), sigma(height*.25f), width(size), n(n) {
        std::mt19937 rng(seed);
        double variance=0, slope=0;
        float longest=1000;
        for(auto& band:bands) {
            band.seed(rng,wind,longest,variance,slope);
            longest=band.wavelength;
        }
        float norm=sigma/std::sqrt(variance);
        rms=norm*std::sqrt(slope);
        chop=std::min(2.18f,.215f/std::max(.0001f,rms));
        threshold=std::clamp(2.02f-.052f*(wind-12)+1.6f*std::max(0.f,1-height/1.65f),1.68f,3.7f);
        for(auto& band:bands) band.power*=norm*norm;
        for(auto& band:bands) for(auto& q:band.modes) {
            q.pos*=norm;
            q.neg*=norm;
        }
        for(int i=0;i<=n;i++) {
            xs.emplace_back(i,n,size,.305f);
            ys.emplace_back(i,n,size,.44f);
        }
    }

    void vertex(int i,int j,float* xyz,float* foam=nullptr) const {
        const float x=xs[i].x, y=ys[j].x;
        float step=std::sqrt(.59f*square(xs[i].step)+.41f*square(ys[j].step));
        Sample s{};
        // Track the variance that survives the local spacing filter
        // so a coarser grid does not abruptly lose all the whitecaps.
        float local=0;
        for(const auto& band:bands) {
            float filter=1-ease((step/band.wavelength-.30f)*1.65f);
            if(filter>0) {
                local+=band.power*square(filter);
                s=s+band.at(x,y)*filter;
            }
        }
        // Smooth to the exact plane of the horizon ring before the
        // last row so the shading normal approaches vertical as well.
        float edge=std::max(std::abs(x),std::abs(y))/width;
        float mix=1-ease((edge-.36f)/.139f);
        s=s*mix;
        xyz[0]=x+chop*s.dx;
        xyz[1]=y+chop*s.dy;
        xyz[2]=s.h+.06f*(square(s.h)-mix*square(sigma));
        if(!foam) return;
        float k=1/std::max(.0001f,std::sqrt(local)*.94f);
        float blend=1-ease((step-2.f)/4.0f);
        float live=ease((s.compression*k-threshold+.36f)/1.21f);
        float recent=ease((s.recent*k-threshold+.53f)/1.66f);
        float old=ease((s.old*k-threshold+.53f)/1.86f);
        *foam=blend*(1-(1-live)*(1-.63f*recent)*(1-.34f*old));
    }

    void evolve(double t,bool probe) {
        C* a=temp.data();
        for(auto& band:bands) band.evolve(fft,a,a+count,a+2*count,a+3*count,t,probe);
    }

    void update(double t,float* xyz,float* foam) {
        evolve(t,false);
        #pragma omp parallel for num_threads(4) schedule(static)
        for(int j=0;j<=n;j++) for(int i=0;i<=n;i++) {
            const int id=j*(n+1)+i;
            vertex(i,j,xyz+3*id,foam+id);
        }
    }

    // A vertical ray in *world* coordinates must intersect the displaced
    // surface, not the unperturbed grid. Test triangles outwards from the
    // rest cell. The interior cut runs from quad corner zero to corner two.
    static int cell(const std::vector<Axis>& axis,float x) {
        auto p=std::lower_bound(axis.begin(),axis.end(),x,
                                [](Axis a,float x){ return a.x<x; });
        return int(p-axis.begin())-1;
    }
    static bool triangle(float x,float y,const float* a,const float* b,const float* c,float& z) {
        float u=b[0]-a[0], v=b[1]-a[1], r=c[0]-a[0], s=c[1]-a[1];
        float det=u*s-v*r;
        if(det<=0) return false;
        float m=((x-a[0])*s-(y-a[1])*r)/det;
        float n=(u*(y-a[1])-v*(x-a[0]))/det;
        if(m<-.00001f || n<-.00001f || m+n>1.00001f) return false;
        z=a[2]+m*(b[2]-a[2])+n*(c[2]-a[2]);
        return true;
    }
    bool probe(float x,float y,float& z) const {
        int cx=cell(xs,x), cy=cell(ys,y);
        if(std::max(std::abs(x),std::abs(y))>width*.5f) return false;
        for(int d=0;d<=24;d++) for(int dy=-d;dy<=d;dy++) for(int dx=-d;dx<=d;dx++) {
            if(std::max(std::abs(dx),std::abs(dy))!=d) continue;
            int i=cx+dx,j=cy+dy;
            if(i<0 || j<0 || i>=n || j>=n) continue;
            float a[3],b[3],c[3],e[3];
            vertex(i,j,a);
            vertex(i+1,j,b);
            vertex(i+1,j+1,c);
            vertex(i,j+1,e);
            if(triangle(x,y,a,b,c,z) || triangle(x,y,a,c,e,z)) return true;
        }
        return false;
    }
};
}

extern "C" {
void* sea_new(float size,int n,float height,float wind,uint32_t seed) {
    try { return new Sea(size,n,height,wind,seed); }
    catch(...) { return nullptr; }
}
void sea_update(Sea* sea,double t,float* xyz,float* foam) { sea->update(t,xyz,foam); }
int sea_probe(Sea* sea,double t,int count,const float* xy,float* z) {
    sea->evolve(t,true);
    int missing=0;
    #pragma omp parallel for num_threads(4) schedule(static) reduction(+:missing)
    for(int i=0;i<count;i++) {
        if(!sea->probe(xy[2*i],xy[2*i+1],z[i])) ++missing;
    }
    return missing;
}
void sea_free(Sea* sea) { delete sea; }
}
