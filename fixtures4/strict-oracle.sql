/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
USE `synthetic`;
CREATE TABLE `accounts` (`id` int NOT NULL, `email` varchar(255) COLLATE utf8mb4_general_ci, `phone` varchar(31) COLLATE utf8mb4_general_ci, `code` varchar(31) COLLATE utf8mb4_general_ci, `status` varchar(10), `joined` date, `doc` json, `note` text COLLATE utf8mb4_general_ci, `age` int, PRIMARY KEY (`id`), UNIQUE KEY `uq_email` (`email`), UNIQUE KEY `uq_code` (`code`), CHECK (`age` >= 0)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `accounts` VALUES (1,'zed@example.test','08123456789','CODE-ONE','a','2024-01-02','{"k":1}','hello note',42),(2,'other@example.test','08987654321','code-two','b','2024-02-03','null','NULL',7),(3,NULL,NULL,NULL,'a','2024-03-04',NULL,'',0),(4,'third@example.test','08111111111','CODE-THREE','b','2024-04-05','"plain"','',9);
CREATE TABLE `orders` (`id` int NOT NULL, `email` varchar(255) COLLATE utf8mb4_general_ci, `amount` decimal(10,2), PRIMARY KEY (`id`), KEY `idx_email` (`email`)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `orders` VALUES (10,'Zed@Example.test ',12.50),(11,'other@example.test',3.25),(12,'nobody@example.test',1.00);
