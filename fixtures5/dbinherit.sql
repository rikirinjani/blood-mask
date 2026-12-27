CREATE DATABASE /*!32312 IF NOT EXISTS*/ `synthetic` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */;
USE `synthetic`;
CREATE TABLE `t` (`code` varchar(50)) ENGINE=InnoDB;
INSERT INTO `t` VALUES ('AbC'),('abc'),('abc ');
