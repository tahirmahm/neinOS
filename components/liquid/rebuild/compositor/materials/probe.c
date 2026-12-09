// SPDX-License-Identifier: MIT
// An owned-texture shader test for an EGL surfaceless Mesa session.
#define _POSIX_C_SOURCE 200809L
#include <EGL/egl.h>
#include <EGL/eglext.h>
#include <GLES3/gl3.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

enum { WIDTH = 960, HEIGHT = 600, SAMPLES = 24, CHANNELS = 4 };

static void fail(const char *message) {
    fprintf(stderr, "%s\n", message);
    exit(EXIT_FAILURE);
}

static EGLDisplay initialize_egl(EGLContext *context, EGLSurface *surface) {
    PFNEGLGETPLATFORMDISPLAYEXTPROC platform_display =
        (PFNEGLGETPLATFORMDISPLAYEXTPROC) eglGetProcAddress("eglGetPlatformDisplayEXT");
    if (!platform_display) {
        fail("EGL_EXT_platform_base is unavailable");
    }
    EGLDisplay display = platform_display(EGL_PLATFORM_SURFACELESS_MESA, EGL_DEFAULT_DISPLAY, NULL);
    if (display == EGL_NO_DISPLAY || !eglInitialize(display, NULL, NULL) || !eglBindAPI(EGL_OPENGL_ES_API)) {
        fail("Could not initialize a surfaceless EGL OpenGL ES display");
    }

    const EGLint wanted[] = {
        EGL_SURFACE_TYPE, EGL_PBUFFER_BIT,
        EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT_KHR,
        EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE
    };
    EGLConfig config;
    EGLint config_count;
    if (!eglChooseConfig(display, wanted, &config, 1, &config_count) || config_count != 1) {
        fail("No RGBA8 OpenGL ES 3 pbuffer configuration");
    }
    const EGLint dimensions[] = { EGL_WIDTH, WIDTH, EGL_HEIGHT, HEIGHT, EGL_NONE };
    const EGLint version[] = { EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE };
    *surface = eglCreatePbufferSurface(display, config, dimensions);
    *context = eglCreateContext(display, config, EGL_NO_CONTEXT, version);
    if (*surface == EGL_NO_SURFACE || *context == EGL_NO_CONTEXT || !eglMakeCurrent(display, *surface, *surface, *context)) {
        fail("Could not make the OpenGL ES 3 pbuffer current");
    }
    return display;
}

static GLuint compile_shader(GLenum type, const char *directory, const char *name) {
    char path[4096];
    int count = snprintf(path, sizeof(path), "%s/%s", directory, name);
    if (count < 0 || count >= (int) sizeof(path)) {
        fail("Shader path is too long");
    }

    FILE *file = fopen(path, "rb");
    if (!file) {
        perror(path);
        exit(EXIT_FAILURE);
    }
    char source[16384];
    size_t read = fread(source, 1, sizeof(source), file);
    int read_error = ferror(file);
    fclose(file);
    if (read == 0 || read >= sizeof(source) || read_error) {
        fail("Invalid shader source file");
    }

    GLuint shader = glCreateShader(type);
    const GLchar *text = source;
    GLint length = (GLint) read;
    glShaderSource(shader, 1, &text, &length);
    glCompileShader(shader);
    GLint compiled;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &compiled);
    if (!compiled) {
        char log[4096];
        glGetShaderInfoLog(shader, sizeof(log), NULL, log);
        fprintf(stderr, "%s: %s\n", name, log);
        exit(EXIT_FAILURE);
    }
    return shader;
}

static GLuint create_program(GLuint vertex, const char *directory, const char *file) {
    GLuint fragment = compile_shader(GL_FRAGMENT_SHADER, directory, file);
    GLuint program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(fragment);
    GLint linked;
    glGetProgramiv(program, GL_LINK_STATUS, &linked);
    if (!linked) {
        char log[4096];
        glGetProgramInfoLog(program, sizeof(log), NULL, log);
        fprintf(stderr, "%s: %s\n", file, log);
        exit(EXIT_FAILURE);
    }
    return program;
}

static GLuint create_texture(int width, int height, const uint8_t *pixels) {
    GLuint texture;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width, height, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
    return texture;
}

static void bind_sampler(GLuint program, const char *name, GLuint unit, GLuint texture) {
    GLint location = glGetUniformLocation(program, name);
    if (location < 0) {
        fail("The shader did not expose a required sampler");
    }
    glActiveTexture(GL_TEXTURE0 + unit);
    glBindTexture(GL_TEXTURE_2D, texture);
    glUniform1i(location, (GLint) unit);
}

static void downsample(GLuint program, GLuint framebuffer, GLuint input, GLuint output, int width, int height) {
    glBindFramebuffer(GL_FRAMEBUFFER, framebuffer);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, output, 0);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) {
        fail("Blur pyramid framebuffer is incomplete");
    }
    glUseProgram(program);
    bind_sampler(program, "source", 0, input);
    glViewport(0, 0, width, height);
    glDrawArrays(GL_TRIANGLES, 0, 3);
}

static void fill_input(uint8_t *pixels) {
    static const uint8_t colors[2][3] = { {24, 40, 62}, {221, 233, 241} };
    for (int y = 0; y < HEIGHT; y++) {
        for (int x = 0; x < WIDTH; x++) {
            int bright = ((x / 48) + (y / 44)) % 2;
            if (x >= 444 && x < 516 && y >= 250 && y < 350) {
                bright = y < 300;
            }
            if (x >= 688 && x < 766 && y >= 272 && y < 328) {
                bright = x >= 730;
            }
            size_t index = ((size_t) y * WIDTH + x) * CHANNELS;
            pixels[index] = colors[bright][0];
            pixels[index + 1] = colors[bright][1];
            pixels[index + 2] = colors[bright][2];
            pixels[index + 3] = 255;
        }
    }
}

static void write_frame(const char *directory, const char *name, const uint8_t *pixels) {
    char path[4096];
    int length = snprintf(path, sizeof(path), "%s/%s.ppm", directory, name);
    if (length < 0 || length >= (int) sizeof(path)) {
        fail("Screenshot path is too long");
    }
    FILE *file = fopen(path, "wb");
    if (!file) {
        perror(path);
        exit(EXIT_FAILURE);
    }
    fprintf(file, "P6\n%d %d\n255\n", WIDTH, HEIGHT);
    for (int y = HEIGHT - 1; y >= 0; y--) {
        uint8_t row[WIDTH * 3];
        for (int x = 0; x < WIDTH; x++) {
            size_t index = ((size_t) y * WIDTH + x) * CHANNELS;
            for (int channel = 0; channel < 3; channel++) {
                row[x * 3 + channel] = pixels[index + channel];
            }
        }
        if (fwrite(row, sizeof(row), 1, file) != 1) {
            fail("Could not write screenshot bytes");
        }
    }
    if (fclose(file) != 0) {
        fail("Could not finish screenshot output");
    }
}

static double milliseconds(void) {
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) {
        fail("Monotonic clock is unavailable");
    }
    return 1000.0 * now.tv_sec + now.tv_nsec / 1000000.0;
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fail("Usage: material-probe SHADER_DIRECTORY OUTPUT_DIRECTORY");
    }

    EGLContext context;
    EGLSurface surface;
    EGLDisplay display = initialize_egl(&context, &surface);
    printf("egl_vendor=%s\nrenderer=%s\ngles=%s\n", eglQueryString(display, EGL_VENDOR),
        glGetString(GL_RENDERER), glGetString(GL_VERSION));

    GLuint vertex = compile_shader(GL_VERTEX_SHADER, argv[1], "fullscreen.vert");
    GLuint pyramid_program = create_program(vertex, argv[1], "down13.frag");
    GLuint glass_program = create_program(vertex, argv[1], "glass.frag");
    glDeleteShader(vertex);

    uint8_t *pixels = malloc((size_t) WIDTH * HEIGHT * CHANNELS);
    if (!pixels) {
        fail("Could not allocate the owned source texture");
    }
    fill_input(pixels);
    GLuint source = create_texture(WIDTH, HEIGHT, pixels);
    GLuint fine = create_texture(WIDTH / 2, HEIGHT / 2, NULL);
    GLuint coarse = create_texture(WIDTH / 4, HEIGHT / 4, NULL);
    GLuint framebuffer;
    glGenFramebuffers(1, &framebuffer);

    double start = milliseconds();
    downsample(pyramid_program, framebuffer, source, fine, WIDTH / 2, HEIGHT / 2);
    downsample(pyramid_program, framebuffer, fine, coarse, WIDTH / 4, HEIGHT / 4);
    glFinish();
    printf("first_pyramid_ms=%.3f\n", milliseconds() - start);

    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    glViewport(0, 0, WIDTH, HEIGHT);
    glUseProgram(glass_program);
    bind_sampler(glass_program, "source", 0, source);
    bind_sampler(glass_program, "frostFine", 1, fine);
    bind_sampler(glass_program, "frostCoarse", 2, coarse);
    GLint mode = glGetUniformLocation(glass_program, "mode");
    static const char *names[] = { "source", "frost", "liquid" };
    for (int i = 0; i < 3; i++) {
        glUniform1i(mode, i);
        glDrawArrays(GL_TRIANGLES, 0, 3);
        glFinish();
        start = milliseconds();
        for (int sample = 0; sample < SAMPLES; sample++) {
            glDrawArrays(GL_TRIANGLES, 0, 3);
            glFinish();
        }
        printf("%s_draw_sync_mean_ms=%.3f\n", names[i], (milliseconds() - start) / SAMPLES);
        glReadPixels(0, 0, WIDTH, HEIGHT, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
        if (glGetError() != GL_NO_ERROR) {
            fail("OpenGL ES draw or readback failed");
        }
        write_frame(argv[2], names[i], pixels);
    }

    free(pixels);
    eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
    eglDestroySurface(display, surface);
    eglDestroyContext(display, context);
    eglTerminate(display);
    return EXIT_SUCCESS;
}
