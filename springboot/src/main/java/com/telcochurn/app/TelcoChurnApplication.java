package com.telcochurn.app;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class TelcoChurnApplication {

    public static void main(String[] args) {
        SpringApplication.run(TelcoChurnApplication.class, args);
    }
}
