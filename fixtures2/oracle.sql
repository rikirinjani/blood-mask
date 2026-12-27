/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
CREATE DATABASE /*!32312 IF NOT EXISTS*/ `synthetic` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_general_ci */;
USE `synthetic`;
CREATE TABLE `contacts` (`id` int, `email` varchar(255) COLLATE utf8mb4_general_ci, `note` text, `data` blob, `empty` varchar(10), `flag` tinyint, `amount` decimal(10,2)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
INSERT INTO `contacts` (`email`,`id`,`note`,`data`,`empty`,`flag`,`amount`) VALUES
('Zed@Example.test',1,'it\'s \\ \n \0 \Z \% \_ ''q''',X'00FF10','',TRUE,-1.5e+10),

(NULL,2,"double ""quoted""",B'010101',NULL,FALSE,.5),

(_utf8mb4'café',3,_binary'raw\0bytes',0xDEADBEEF,'x',1,0);
INSERT INTO `synthetic`.`contacts` SET `id`=4,`email`='set@example.test',`note`='set form';
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;
/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
