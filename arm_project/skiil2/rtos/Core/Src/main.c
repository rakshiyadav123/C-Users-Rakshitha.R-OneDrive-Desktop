/* USER CODE BEGIN Header */
/*
 * Project: Bare-Metal Blocking Trap
 * Board: STM32F401RE
 *
 * PA0  - Potentiometer (ADC1_IN0)
 * PA1  - LED1
 * PC1  - LED4 (Mute Indicator)
 * PC0  - RGB RED (Alarm Indicator)
 * PA4  - BUZZER
 * PC13 - B1 Push Button
 * PA2  - USART2 TX
 * PA3  - USART2 RX
 */
/* USER CODE END Header */

#include "main.h"
#include <stdio.h>
#include <string.h>

/* Peripheral handles */
ADC_HandleTypeDef hadc1;
UART_HandleTypeDef huart2;

/* Timing variables */
static uint32_t last_led_tick = 0;
static uint32_t last_log_tick = 0;
static uint32_t last_btn_tick = 0;

/* State variables */
static uint8_t alarm_muted = 0;
static uint8_t prev_btn = GPIO_PIN_SET;

static char uart_buf[128];

/* Function prototypes */
void SystemClock_Config(void);
void Error_Handler(void);

static void MX_GPIO_Init(void);
static void MX_ADC1_Init(void);
static void MX_USART2_UART_Init(void);

static void UART_Print(const char *s);
static uint16_t Read_Pot_Raw(void);
static void Start_Alarm(void);

/* Pin definitions */
#define LED1_PIN       GPIO_PIN_1
#define BUZZER_PIN     GPIO_PIN_4
#define RGB_RED_PIN    GPIO_PIN_0
#define LED4_PIN       GPIO_PIN_1
#define BUTTON_PIN     GPIO_PIN_13

/* UART print */
static void UART_Print(const char *s)
{
    HAL_UART_Transmit(&huart2,
                      (uint8_t *)s,
                      (uint16_t)strlen(s),
                      HAL_MAX_DELAY);
}

/* Read potentiometer */
static uint16_t Read_Pot_Raw(void)
{
    uint16_t value = 0;

    if (HAL_ADC_Start(&hadc1) == HAL_OK)
    {
        if (HAL_ADC_PollForConversion(&hadc1, 100) == HAL_OK)
        {
            value = (uint16_t)HAL_ADC_GetValue(&hadc1);
        }

        HAL_ADC_Stop(&hadc1);
    }

    return value;
}

/* Blocking alarm: 1500 ms */
static void Start_Alarm(void)
{
    UART_Print("[ALARM] Threshold exceeded!\r\n");

    /* Buzzer ON - PA4 */
    HAL_GPIO_WritePin(GPIOA,
                      BUZZER_PIN,
                      GPIO_PIN_SET);

    /* RGB RED ON - PC0 */
    HAL_GPIO_WritePin(GPIOC,
                      RGB_RED_PIN,
                      GPIO_PIN_SET);

    /* Blocking delay */
    HAL_Delay(1500);

    /* Buzzer OFF */
    HAL_GPIO_WritePin(GPIOA,
                      BUZZER_PIN,
                      GPIO_PIN_RESET);

    /* RGB RED OFF */
    HAL_GPIO_WritePin(GPIOC,
                      RGB_RED_PIN,
                      GPIO_PIN_RESET);

    /*
     * Ignore button presses that occurred
     * during the blocking alarm.
     */
    prev_btn = HAL_GPIO_ReadPin(GPIOC, BUTTON_PIN);
    last_btn_tick = HAL_GetTick();

    UART_Print("[ALARM] Beep finished!\r\n");
}

/* MAIN */
int main(void)
{
    HAL_Init();

    SystemClock_Config();

    MX_GPIO_Init();
    MX_ADC1_Init();
    MX_USART2_UART_Init();

    UART_Print("\r\n");
    UART_Print("================================\r\n");
    UART_Print("STM32 BARE-METAL SYSTEM STARTED\r\n");
    UART_Print("================================\r\n");

    while (1)
    {
        uint32_t now = HAL_GetTick();

        /* --------------------------------
         * 1. BUTTON CHECK - PC13
         * -------------------------------- */

        if ((now - last_btn_tick) >= 30U)
        {
            last_btn_tick = now;

            uint8_t btn =
                HAL_GPIO_ReadPin(GPIOC, BUTTON_PIN);

            if ((btn == GPIO_PIN_RESET) &&
                (prev_btn == GPIO_PIN_SET))
            {
                alarm_muted ^= 1U;

                /* LED4 - PC1 */
                HAL_GPIO_WritePin(GPIOC,
                                  LED4_PIN,
                                  alarm_muted ?
                                  GPIO_PIN_SET :
                                  GPIO_PIN_RESET);

                if (alarm_muted)
                {
                    UART_Print("[BTN] Alarm MUTED!\r\n");
                }
                else
                {
                    UART_Print("[BTN] Alarm UNMUTED!\r\n");
                }
            }

            prev_btn = btn;
        }

        /* --------------------------------
         * 2. LED1 BLINK - EVERY 200 ms
         * -------------------------------- */

        now = HAL_GetTick();

        if ((now - last_led_tick) >= 200U)
        {
            last_led_tick = now;

            HAL_GPIO_TogglePin(GPIOA, LED1_PIN);
        }

        /* --------------------------------
         * 3. ADC + UART - EVERY 500 ms
         * -------------------------------- */

        now = HAL_GetTick();

        if ((now - last_log_tick) >= 500U)
        {
            last_log_tick = now;

            uint16_t raw = Read_Pot_Raw();

            uint32_t pct =
                ((uint32_t)raw * 100U) / 4095U;

            snprintf(uart_buf,
                     sizeof(uart_buf),
                     "[BAREMETAL t=%lu ms] Pot: %lu%% | Muted: %u\r\n",
                     (unsigned long)now,
                     (unsigned long)pct,
                     alarm_muted);

            UART_Print(uart_buf);

            /* --------------------------------
             * 4. ALARM THRESHOLD
             * -------------------------------- */

            if ((pct > 70U) && (alarm_muted == 0U))
            {
                Start_Alarm();

                /*
                 * Restart log timer.
                 * Next log occurs 500 ms after
                 * the 1500 ms blocking alarm.
                 */
                last_log_tick = HAL_GetTick();
            }
        }
    }
}

/* --------------------------------
 * SYSTEM CLOCK CONFIGURATION
 * HSI 16 MHz -> PLL -> 84 MHz
 * -------------------------------- */

void SystemClock_Config(void)
{
    RCC_OscInitTypeDef RCC_OscInitStruct = {0};
    RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

    __HAL_RCC_PWR_CLK_ENABLE();

    __HAL_PWR_VOLTAGESCALING_CONFIG(
        PWR_REGULATOR_VOLTAGE_SCALE2
    );

    RCC_OscInitStruct.OscillatorType =
        RCC_OSCILLATORTYPE_HSI;

    RCC_OscInitStruct.HSIState = RCC_HSI_ON;

    RCC_OscInitStruct.HSICalibrationValue =
        RCC_HSICALIBRATION_DEFAULT;

    RCC_OscInitStruct.PLL.PLLState = RCC_PLL_ON;
    RCC_OscInitStruct.PLL.PLLSource =
        RCC_PLLSOURCE_HSI;

    RCC_OscInitStruct.PLL.PLLM = 16;
    RCC_OscInitStruct.PLL.PLLN = 336;
    RCC_OscInitStruct.PLL.PLLP = RCC_PLLP_DIV4;
    RCC_OscInitStruct.PLL.PLLQ = 7;

    if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
    {
        Error_Handler();
    }

    RCC_ClkInitStruct.ClockType =
        RCC_CLOCKTYPE_HCLK |
        RCC_CLOCKTYPE_SYSCLK |
        RCC_CLOCKTYPE_PCLK1 |
        RCC_CLOCKTYPE_PCLK2;

    RCC_ClkInitStruct.SYSCLKSource =
        RCC_SYSCLKSOURCE_PLLCLK;

    RCC_ClkInitStruct.AHBCLKDivider =
        RCC_SYSCLK_DIV1;

    RCC_ClkInitStruct.APB1CLKDivider =
        RCC_HCLK_DIV2;

    RCC_ClkInitStruct.APB2CLKDivider =
        RCC_HCLK_DIV1;

    if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct,
                            FLASH_LATENCY_2) != HAL_OK)
    {
        Error_Handler();
    }
}

/* --------------------------------
 * ADC1 INITIALIZATION
 * -------------------------------- */

static void MX_ADC1_Init(void)
{
    ADC_ChannelConfTypeDef sConfig = {0};

    hadc1.Instance = ADC1;

    hadc1.Init.ClockPrescaler =
        ADC_CLOCK_SYNC_PCLK_DIV4;

    hadc1.Init.Resolution =
        ADC_RESOLUTION_12B;

    hadc1.Init.ScanConvMode = DISABLE;
    hadc1.Init.ContinuousConvMode = DISABLE;
    hadc1.Init.DiscontinuousConvMode = DISABLE;

    hadc1.Init.ExternalTrigConvEdge =
        ADC_EXTERNALTRIGCONVEDGE_NONE;

    hadc1.Init.ExternalTrigConv =
        ADC_SOFTWARE_START;

    hadc1.Init.DataAlign =
        ADC_DATAALIGN_RIGHT;

    hadc1.Init.NbrOfConversion = 1;
    hadc1.Init.DMAContinuousRequests = DISABLE;
    hadc1.Init.EOCSelection = ADC_EOC_SINGLE_CONV;

    if (HAL_ADC_Init(&hadc1) != HAL_OK)
    {
        Error_Handler();
    }

    sConfig.Channel = ADC_CHANNEL_0;
    sConfig.Rank = 1;

    sConfig.SamplingTime =
        ADC_SAMPLETIME_84CYCLES;

    if (HAL_ADC_ConfigChannel(&hadc1,
                              &sConfig) != HAL_OK)
    {
        Error_Handler();
    }
}

/* --------------------------------
 * USART2 INITIALIZATION
 * -------------------------------- */

static void MX_USART2_UART_Init(void)
{
    huart2.Instance = USART2;

    huart2.Init.BaudRate = 115200;
    huart2.Init.WordLength = UART_WORDLENGTH_8B;
    huart2.Init.StopBits = UART_STOPBITS_1;
    huart2.Init.Parity = UART_PARITY_NONE;
    huart2.Init.Mode = UART_MODE_TX_RX;
    huart2.Init.HwFlowCtl = UART_HWCONTROL_NONE;
    huart2.Init.OverSampling = UART_OVERSAMPLING_16;

    if (HAL_UART_Init(&huart2) != HAL_OK)
    {
        Error_Handler();
    }
}

/* --------------------------------
 * GPIO INITIALIZATION
 * -------------------------------- */

static void MX_GPIO_Init(void)
{
    GPIO_InitTypeDef GPIO_InitStruct = {0};

    /* Enable GPIO clocks */
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOC_CLK_ENABLE();

    /* Initial output states */
    HAL_GPIO_WritePin(GPIOA,
                      LED1_PIN | BUZZER_PIN,
                      GPIO_PIN_RESET);

    HAL_GPIO_WritePin(GPIOC,
                      RGB_RED_PIN | LED4_PIN,
                      GPIO_PIN_RESET);

    /* PA0 - Potentiometer */
    GPIO_InitStruct.Pin = GPIO_PIN_0;
    GPIO_InitStruct.Mode = GPIO_MODE_ANALOG;
    GPIO_InitStruct.Pull = GPIO_NOPULL;

    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

    /* PA1 - LED1, PA4 - Buzzer */
    GPIO_InitStruct.Pin =
        LED1_PIN | BUZZER_PIN;

    GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
    GPIO_InitStruct.Pull = GPIO_NOPULL;
    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;

    HAL_GPIO_Init(GPIOA, &GPIO_InitStruct);

    /* PC0 - RGB RED, PC1 - LED4 */
    GPIO_InitStruct.Pin =
        RGB_RED_PIN | LED4_PIN;

    GPIO_InitStruct.Mode = GPIO_MODE_OUTPUT_PP;
    GPIO_InitStruct.Pull = GPIO_NOPULL;
    GPIO_InitStruct.Speed = GPIO_SPEED_FREQ_LOW;

    HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);

    /* PC13 - B1 push button */
    GPIO_InitStruct.Pin = BUTTON_PIN;
    GPIO_InitStruct.Mode = GPIO_MODE_INPUT;
    GPIO_InitStruct.Pull = GPIO_NOPULL;

    HAL_GPIO_Init(GPIOC, &GPIO_InitStruct);
}

/* --------------------------------
 * ERROR HANDLER
 * -------------------------------- */

void Error_Handler(void)
{
    __disable_irq();

    while (1)
    {
    }
}
